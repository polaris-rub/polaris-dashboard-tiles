#!/usr/bin/env python
from datetime import datetime, timezone
import json
import os
import sys
import time
import argparse
from collections import defaultdict
from vendor.engine_utils.checkpoint_service import WriteBehindResultsCache, flush_result, flush_checkpoint
from vendor.engine_utils.iterative_statement_streaming import stream_statements
from vendor.engine_utils.utils import save_results
from vendor.engine_utils.result_fetcher_service import ResultFetcher
# ======================================================================
# Engine Configuration
# ======================================================================
ENGINE_NAME = "moodle_student_engagement_risk"

PROCESSED_OBJECT_KEY = "course"
PROCESSED_OBJECTS_KEYS = [PROCESSED_OBJECT_KEY]
CHECKPOINT_THRESHOLD = 10000
# ======================================================================
# Filters and Type Definitions
# ======================================================================
# Moodle xAPI URIs (identisch zu moodle_course_engagement_overview)
VERB_ACCESSED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/accessed"
COURSE_TYPE_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course"
ENGAGEMENT_TYPES = [
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/book",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/resource",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/url",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/page",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/folder",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/quiz",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/assign",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/forum",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/lesson",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/h5pactivity",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/scorm",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/workshop",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/glossary",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/wiki",
]
BASE_FILTERS = [
    {
        "key": "context.extensions",
        "extensions_key": "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles",
        "values": ["student"]
    }
]
# ======================================================================
# Risiko-Heuristik (illustrativ, nicht empirisch validiert)
# ======================================================================
# Ein Studierender gilt als "auffällig", wenn seine Aktivität der letzten
# 7 Tage unter RISK_RATIO_THRESHOLD * eigenem historischem Wochendurchschnitt
# liegt - aber nur, wenn genug Beobachtungszeit und Grundaktivität vorliegt,
# um das nicht mit "war schon immer wenig aktiv" oder "gerade erst angefangen"
# zu verwechseln.
RISK_RATIO_THRESHOLD = 0.3
MIN_BASELINE_PER_WEEK = 0.5
MIN_OBSERVATION_WEEKS = 2.0
# ======================================================================
# Helper functions (Filter/Extraktion identisch zu moodle_course_engagement_overview)
# ======================================================================
def passes_filters(stmt: dict, filters: list[dict]) -> bool:
    """Check whether the statement matches all active filters."""
    for f in filters:
        if f["key"] == "context.platform":
            platform = stmt.get("context", {}).get("platform", "")
            if platform not in f["values"]:
                return False
        elif f["key"] == "context.extensions":
            ext_value = stmt.get("context", {}).get("extensions", {}).get(f["extensions_key"], "")
            if ext_value not in f["values"]:
                return False
    return True
def extract_course_id(stmt: dict) -> str | None:
    """Extract the course ID from context.contextActivities.grouping."""
    grouping = stmt.get("context", {}).get("contextActivities", {}).get("grouping", [])
    for g in grouping:
        if g.get("definition", {}).get("type") == COURSE_TYPE_URI:
            if "id=" in g.get("id", ""):
                return g["id"].split("id=")[-1]
    return None
def extract_student_id(stmt: dict) -> str | None:
    """
    Extract a pseudonymous student identifier from the actor.
    Zwei Formate kommen vor: actor.account.name (unsere aelteren Test-Accounts)
    und actor.mbox (echte, eingewilligte Nutzer, von Polaris selbst
    pseudonymisiert als "mailto:<id>-polaris-id@polaris.com").
    """
    account_name = stmt.get("actor", {}).get("account", {}).get("name")
    if account_name:
        return account_name
    mbox = stmt.get("actor", {}).get("mbox")
    if mbox:
        return mbox.replace("mailto:", "")
    return None
def is_engagement_event(stmt: dict, engagement_types: list[str]) -> bool:
    """Returns True if the statement is an access to a tracked engagement type."""
    verb = stmt.get("verb", {}).get("id", "")
    obj_type = stmt.get("object", {}).get("definition", {}).get("type", "")
    return verb == VERB_ACCESSED_URI and obj_type in engagement_types
def empty_course_data() -> dict:
    return {
        "students": {},
        "flagged_count": 0,
        "total_students": 0,
        "flagged_pct": 0.0,
        "last_updated": "",
    }
def ensure_course_data_shape(course_data: dict) -> dict:
    """Backfill fields missing on results written by an older engine version."""
    for key, default in empty_course_data().items():
        course_data.setdefault(key, default)
    return course_data
def empty_student_data() -> dict:
    return {
        "first_seen": "",
        "last_seen": "",
        "total_count": 0,
        "recent_7_days_count": 0,
        "baseline_per_week": None,
        "recent_per_week": 0,
        "ratio": None,
        "flagged": False,
    }
def ensure_student_data_shape(student_data: dict) -> dict:
    for key, default in empty_student_data().items():
        student_data.setdefault(key, default)
    return student_data
def compute_student_risk(student_data: dict, now: datetime) -> None:
    """Recomputes baseline/recent/ratio/flagged in-place from the cumulative counters."""
    total = student_data["total_count"]
    recent = student_data["recent_7_days_count"]
    older = total - recent
    first_seen = datetime.fromisoformat(student_data["first_seen"])
    observed_days = (now - first_seen).total_seconds() / 86400
    baseline_weeks = max((observed_days - 7) / 7, 0.0)
    if baseline_weeks >= MIN_OBSERVATION_WEEKS and older > 0:
        baseline_per_week = older / baseline_weeks
    else:
        baseline_per_week = None
    student_data["baseline_per_week"] = round(baseline_per_week, 2) if baseline_per_week else None
    student_data["recent_per_week"] = recent
    if baseline_per_week and baseline_per_week >= MIN_BASELINE_PER_WEEK:
        ratio = recent / baseline_per_week
        student_data["ratio"] = round(ratio, 2)
        student_data["flagged"] = ratio < RISK_RATIO_THRESHOLD
    else:
        student_data["ratio"] = None
        student_data["flagged"] = False
# ======================================================================
# Utility: Reset function (with confirmation)
# ======================================================================
def reset_server_data(api_url: str, analytics_token: str):
    """Clears all course results and the central checkpoint on the server."""
    print("\n!!! SERVER RESET MODE ENABLED !!!")
    print(f"Engine: {ENGINE_NAME}")
    print("This will clear ALL course results and the central checkpoint.\n")
    confirm = input("Really reset ALL courses for this engine? [y/N]: ").strip().lower()
    if confirm not in ("y", "yes"):
        print("[ABORT] Server reset cancelled.")
        return
    try:
        fetcher = ResultFetcher(api_url, analytics_token, ENGINE_NAME)
        checkpoint = fetcher.get("central_checkpoint", {}) or {}
        course_entries = checkpoint.get("course", {}) or {}
        course_ids = list(course_entries.keys())
        print(f"[INFO] Found {len(course_ids)} course entries in central checkpoint.")
        for cid in course_ids:
            context_id = f"course_{cid}"
            save_results(api_url, analytics_token, {"result": {}, "context_id": context_id})
            print(f"[OK] Cleared course context: {context_id}")
        save_results(api_url, analytics_token, {"result": {}, "context_id": "central_checkpoint"})
        print("[OK] Cleared context: central_checkpoint")
        print("\n[SUCCESS] Server reset completed.\n")
    except Exception as e:
        print(f"[ERROR] Server reset failed: {e}")
# ======================================================================
# Local file streaming (alternative to API)
# ======================================================================
def stream_local_file(file_path: str, process_statement_fn,
                      checkpoint_threshold: int = CHECKPOINT_THRESHOLD):
    """
    Reads xAPI statements from a local JSON file and writes all results
    as JSON files into the same directory - no API calls are made.
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"Local statement file not found: {file_path}")
    output_dir = os.path.dirname(os.path.abspath(file_path))
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Reading statements from: {file_path}")
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Results will be written to: {output_dir}")
    with open(file_path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if isinstance(raw, list):
        statements = raw
    elif isinstance(raw, dict) and "statements" in raw:
        statements = raw["statements"]
    else:
        raise ValueError(
            "Unsupported file format. Expected a JSON array or an object with a 'statements' key."
        )
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Loaded {len(statements)} statements from file.")
    def store_fun(context_id: str, result: dict):
        out_path = os.path.join(output_dir, f"result_{context_id}.json")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Written: {out_path}")
    def flush_checkpoint_local(processed_statement_count, processed_objects):
        checkpoint = {
            "last_object_id": None,
            "processed_statement_count": processed_statement_count,
            **processed_objects,
        }
        store_fun("central_checkpoint", checkpoint)
    def load_fun(context_id: str):
        return None
    results_cache = WriteBehindResultsCache(500, loader=load_fun, storer=store_fun)
    processed_objects = defaultdict(dict)
    processed_statement_count = 0
    current_chunk = 0
    start = time.time()
    for stmt in statements:
        affected = process_statement_fn(results_cache, stmt)
        if affected is not None:
            for obj_type, obj_ids in affected.items():
                if obj_ids:
                    for oid in obj_ids:
                        processed_objects[obj_type][oid] = {}
        processed_statement_count += 1
        current_chunk += 1
        if current_chunk >= checkpoint_threshold:
            results_cache.flush_dirty_entries()
            flush_checkpoint_local(processed_statement_count, dict(processed_objects))
            current_chunk = 0
    results_cache.flush_dirty_entries()
    flush_checkpoint_local(processed_statement_count, dict(processed_objects))
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Processed {processed_statement_count} statements "
          f"in {time.time() - start:.2f}s")
# ======================================================================
# Engine logic
# ======================================================================
activity_type_counter = {}
def process_statement(results_cache: WriteBehindResultsCache, stmt: dict,
                      engagement_types: list[str], filters: list[dict]):
    """Processes 'accessed' statements and aggregates per-student activity trends per course."""
    if not passes_filters(stmt, filters):
        return
    if not is_engagement_event(stmt, engagement_types):
        return
    obj_type = stmt.get("object", {}).get("definition", {}).get("type", "")
    activity_type_counter[obj_type] = activity_type_counter.get(obj_type, 0) + 1
    course_id = extract_course_id(stmt)
    student_id = extract_student_id(stmt)
    if not course_id or not student_id:
        return
    timestamp = datetime.fromisoformat(stmt["timestamp"].replace("Z", "+00:00")).astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    age_days = (now.date() - timestamp.date()).days
    course_key = f"course_{course_id}"
    course_data = results_cache.get(course_key)
    course_data = ensure_course_data_shape(course_data) if course_data else empty_course_data()
    student_data = course_data["students"].get(student_id)
    student_data = ensure_student_data_shape(student_data) if student_data else empty_student_data()
    ts_iso = timestamp.isoformat()
    if not student_data["first_seen"] or ts_iso < student_data["first_seen"]:
        student_data["first_seen"] = ts_iso
    if not student_data["last_seen"] or ts_iso > student_data["last_seen"]:
        student_data["last_seen"] = ts_iso
    student_data["total_count"] += 1
    if age_days <= 7:
        student_data["recent_7_days_count"] += 1
    compute_student_risk(student_data, now)
    course_data["students"][student_id] = student_data
    flagged_count = sum(1 for s in course_data["students"].values() if s["flagged"])
    total_students = len(course_data["students"])
    course_data["flagged_count"] = flagged_count
    course_data["total_students"] = total_students
    course_data["flagged_pct"] = round(flagged_count / total_students * 100, 1) if total_students else 0.0
    course_data["last_updated"] = now.isoformat()
    results_cache.put(course_key, course_data)
    return {PROCESSED_OBJECT_KEY: [course_id]}
# ======================================================================
# Main entry point
# ======================================================================
def main(analytics_token: str, api_url: str,
         include_non_students: bool = False,
         fresh_start: bool = False,
         reset_server: bool = False,
         local_file: str | None = None):
    if reset_server:
        reset_server_data(api_url, analytics_token)
        return
    start = time.time()
    engagement_types = ENGAGEMENT_TYPES.copy()
    filters = (
        [f for f in BASE_FILTERS if f["key"] != "context.extensions"]
        if include_non_students
        else BASE_FILTERS.copy()
    )
    if include_non_students:
        print("  Including non-student events in analysis.")
    else:
        print("  Restricting analysis to student role events only.")
    def wrapped_process(results_cache, stmt):
        return process_statement(results_cache, stmt, engagement_types, filters)
    if local_file:
        print(f"  Source: local file ({local_file})")
        stream_local_file(
            file_path=local_file,
            process_statement_fn=wrapped_process,
            checkpoint_threshold=CHECKPOINT_THRESHOLD,
        )
    else:
        print("  Source: API")
        stream_statements(
            analytics_token,
            api_url,
            fresh_start,
            PROCESSED_OBJECTS_KEYS,
            engine_name=ENGINE_NAME,
            process_statement=wrapped_process,
            checkpoint_threshold=CHECKPOINT_THRESHOLD,
            checkpoint_context_id="central_checkpoint"
        )
    print("\nActivity type summary:")
    if activity_type_counter:
        for a_type, count in sorted(activity_type_counter.items(), key=lambda x: x[0]):
            short_type = a_type.split("/")[-1]
            print(f"  {short_type:15s}: {count}x")
    else:
        print("  (no engagement events found)")
    elapsed = time.time() - start
    print(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')} Elapsed time: {elapsed:.2f}s")
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Moodle Student Engagement Risk Engine")
    parser.add_argument("analytics_token", nargs="?", default=os.environ.get("ANALYTICS_TOKEN"),
                        help="Analytics token for the API (default: env ANALYTICS_TOKEN)")
    parser.add_argument("api_url", nargs="?", default=os.environ.get("POLARIS_URL"),
                        help="Base API URL (default: env POLARIS_URL)")
    parser.add_argument("--include-non-students", action="store_true",
                        help="Include events from non-student roles")
    parser.add_argument("--fresh-start", action="store_true",
                        help="Start processing from scratch (only relevant in API mode)")
    parser.add_argument("--reset-server", action="store_true",
                        help="Clear server-side results and checkpoints")
    parser.add_argument("--local-file", metavar="PATH",
                        help="Path to a local JSON file with xAPI statements "
                             "(array or {\"statements\": [...]}). "
                             "If set, the API is not queried for statements.")
    parser.add_argument("--loop-seconds", type=int, metavar="N",
                        help="Re-run continuously every N seconds instead of once "
                             "(for live demos).")
    args = parser.parse_args()
    if not (args.analytics_token and args.api_url):
        parser.error("analytics_token and api_url are required "
                     "(as arguments or via the environment variables ANALYTICS_TOKEN and POLARIS_URL)")
    if args.loop_seconds:
        fresh_start = args.fresh_start
        iteration = 0
        try:
            while True:
                iteration += 1
                print(f"\n=== Loop-Durchlauf {iteration} ({time.strftime('%Y-%m-%d %H:%M:%S')}) ===")
                main(
                    args.analytics_token,
                    args.api_url,
                    include_non_students=args.include_non_students,
                    fresh_start=fresh_start,
                    reset_server=args.reset_server,
                    local_file=args.local_file,
                )
                fresh_start = False
                time.sleep(args.loop_seconds)
        except KeyboardInterrupt:
            print("\n[ABORT] Loop durch Nutzer gestoppt.")
    else:
        main(
            args.analytics_token,
            args.api_url,
            include_non_students=args.include_non_students,
            fresh_start=args.fresh_start,
            reset_server=args.reset_server,
            local_file=args.local_file,
        )
