#!/usr/bin/env python
from datetime import datetime, timezone, timedelta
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
#ENGINE_NAME = "moodle_course_engagement_overview"
#ENGINE_NAME = "moodle_course_activity_overview"
ENGINE_NAME = "moodle_course_activity_over_time"


PROCESSED_OBJECT_KEY = "course"
PROCESSED_OBJECTS_KEYS = [PROCESSED_OBJECT_KEY]
CHECKPOINT_THRESHOLD = 10000
# ======================================================================
# Filters and Type Definitions
# ======================================================================
# Moodle xAPI URIs
VERB_ACCESSED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/accessed"
COURSE_TYPE_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course"
# All activity types that count as "engagement" (materials + interactive activities)
ENGAGEMENT_TYPES = [
    # Lernmaterialien
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/book",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/resource",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/url",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/page",
    "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/folder",
    # Interaktive Aktivitäten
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
# Student-only filter
BASE_FILTERS = [
    {
        "key": "context.extensions",
        "extensions_key": "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles",
        "values": ["student"]
    }
]


# Hour slots: 0–23
HOURS_PER_DAY = 24
# Weekdays: 0=Monday … 6=Sunday
DAYS_PER_WEEK = 7
WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# Lowercase English weekday keys (0=Monday … 6=Sunday), matching the
# dashboard-components WeekdayTimeChartComponent data shape.
WEEKDAY_KEYS_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
# Rolling windows consumed by ActivityTimeOverviewComponent (moodle_course_activity_over_time).
TIME_WINDOWS = ["total", "today", "yesterday", "last_7_days", "last_30_days", "last_365_days"]


def semester_key(day) -> str:
    """Semester-Schluessel eines Datums: Sommersemester 1.4.-30.9. ("sose2026"),
    Wintersemester 1.10.-31.3. ("wise2025_2026"). Muss exakt zu
    window.PolarisSemester.*.key im Moodle-Dashboard (dashboards.mustache) passen.
    Semester-Fenster werden - anders als die rollenden Fenster - nach dem Datum
    der Aktivitaet selbst einsortiert und laufen daher nie "ab": beim
    Semesterwechsel wird aus "aktuell" nur ein anderer Schluessel, es muss
    nichts umkopiert werden."""
    if 4 <= day.month <= 9:
        return f"sose{day.year}"
    start_year = day.year if day.month >= 10 else day.year - 1
    return f"wise{start_year}_{start_year + 1}"
# ======================================================================
# Helper functions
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
def is_engagement_event(stmt: dict, engagement_types: list[str]) -> bool:
    """Returns True if the statement is an access to a tracked engagement type."""
    verb = stmt.get("verb", {}).get("id", "")
    obj_type = stmt.get("object", {}).get("definition", {}).get("type", "")
    return verb == VERB_ACCESSED_URI and obj_type in engagement_types
def empty_course_data() -> dict:
    return {
        # Aktivität pro Stunde des Tages (0–23)
        "activity_by_hour": [0] * HOURS_PER_DAY,
        # Aktivität pro Wochentag (0=Mo … 6=So)
        "activity_by_weekday": [0] * DAYS_PER_WEEK,
        # Aktivität pro Wochentag × Stunde (7 Zeilen à 24 Werte, 0=Mo … 6=So)
        "activity_heatmap": [[0] * HOURS_PER_DAY for _ in range(DAYS_PER_WEEK)],
        # Rohe Zähler für Aktualitätsfenster
        "views": {
            "today": 0,
            "yesterday": 0,
            "last_7_days": 0,
            "since_course_begin": 0,
        },
        # Peak-Stunde und Peak-Tag (wird fortlaufend aktualisiert)
        "peak_hour": None,
        "peak_weekday": None,
        # Anteil Wochenend-Aktivität in Prozent
        "weekend_activity_pct": 0.0,
        # Verhältnis Abend- zu Tagesaktivität (18–23 Uhr vs. 08–17 Uhr)
        "evening_vs_daytime_ratio": 0.0,
        # Letzter Zeitstempel (ISO-String)
        "last_seen": "",
        # Kalendertag (ISO-Datum), auf den sich "today"/"yesterday" gerade beziehen.
        # Noetig, um diese Fenster bei Tageswechsel zurueckzusetzen - siehe
        # reset_daily_windows_if_needed().
        "today_date": "",
        "yesterday_date": "",
        # Zugriffe je Aktivitätstyp (z.B. "book", "quiz") je Zeitfenster, fuer die
        # Modulnutzungs-Kachel - gleiche Zeitfenster wie die Heatmap (TIME_WINDOWS).
        "activity_type_counts": {window: {} for window in TIME_WINDOWS},
        # Zugriffe je Verb (z.B. "answered", "completed", "submitted") je
        # Zeitfenster, fuer die Verb-Nutzungs-Kachel. Anders als
        # activity_type_counts NICHT auf "accessed" beschraenkt - hier
        # zaehlen alle Verben, damit man sieht was ausser reinem Ansehen
        # noch passiert (accessed selbst wird in der Kachel ausgeblendet).
        "verb_counts": {window: {} for window in TIME_WINDOWS},
        # Wochentag × Stunde je Zeitfenster, für dashboard-components'
        # ActivityTimeOverviewComponent (Engine-Name moodle_course_activity_over_time).
        **{
            window: {day: [0] * HOURS_PER_DAY for day in WEEKDAY_KEYS_EN}
            for window in TIME_WINDOWS
        },
    }
def ensure_course_data_shape(course_data: dict) -> dict:
    """Backfill fields missing on results written by an older engine version."""
    for key, default in empty_course_data().items():
        course_data.setdefault(key, default)
    # Migration: activity_type_counts war frueher ein flaches {typ: count}-Dict
    # ohne Zeitfenster. Alte Form erkennen (Werte sind int statt dict) und ersetzen.
    counts = course_data.get("activity_type_counts")
    if not counts or any(not isinstance(v, dict) for v in counts.values()):
        course_data["activity_type_counts"] = {window: {} for window in TIME_WINDOWS}
    return course_data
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
    as JSON files into the same directory — no API calls are made.
    The file must contain either:
      - a JSON array of statement objects: [ {...}, {...}, ... ]
      - a JSON object with a "statements" key:  { "statements": [ {...}, ... ] }
    Output files are written next to the input file:
      result_<context_id>.json   (one per course + one central_checkpoint)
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
        """Write a single result dict to output_dir/result_<context_id>.json."""
        out_path = os.path.join(output_dir, f"result_{context_id}.json")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Written: {out_path}")
    def flush_checkpoint_local(processed_statement_count, processed_objects):
        """Write the central checkpoint to output_dir/result_central_checkpoint.json."""
        checkpoint = {
            "last_object_id": None,
            "processed_statement_count": processed_statement_count,
            **processed_objects,
        }
        store_fun("central_checkpoint", checkpoint)
    # Local mode: no remote loading — always start fresh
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
    # Final flush
    results_cache.flush_dirty_entries()
    flush_checkpoint_local(processed_statement_count, dict(processed_objects))
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Processed {processed_statement_count} statements "
          f"in {time.time() - start:.2f}s")
# ======================================================================
# Engine logic
# ======================================================================
activity_type_counter = {}
def reset_daily_windows_if_needed(course_data: dict, now: datetime) -> None:
    """
    "today"/"yesterday" werden inkrementell befuellt und nie automatisch
    geleert - laeuft main.py ueber einen Tageswechsel hinweg (z.B. im
    --loop-seconds-Modus), sammeln sich sonst mehrere Kalendertage in
    diesen eigentlich tagesbezogenen Fenstern an (sichtbar z.B. an zwei
    befuellten Wochentagen in "today"). Deshalb bei erkanntem Tageswechsel
    einmalig zuruecksetzen, bevor der aktuelle Statement-Batch verarbeitet wird.
    """
    today_iso = now.date().isoformat()
    if course_data.get("today_date") != today_iso:
        # Tageswechsel erkannt: was bis eben "today" war, ist jetzt "yesterday" -
        # erst uebernehmen, dann "today" fuer den neuen Tag leeren. Vorher wurden
        # "today" und "yesterday" unabhaengig voneinander anhand ihres jeweils
        # eigenen (unterschiedlichen) Datums-Markers zurueckgesetzt, wodurch die
        # Daten von "today" beim Tageswechsel nie in "yesterday" landeten, sondern
        # schlicht verloren gingen (views.yesterday blieb dauerhaft 0).
        course_data["yesterday"] = course_data.get(
            "today", {day: [0] * HOURS_PER_DAY for day in WEEKDAY_KEYS_EN}
        )
        course_data["activity_type_counts"]["yesterday"] = course_data["activity_type_counts"].get("today", {})
        course_data["verb_counts"]["yesterday"] = course_data["verb_counts"].get("today", {})
        course_data["views"]["yesterday"] = course_data["views"].get("today", 0)
        course_data["yesterday_date"] = course_data.get("today_date", "")

        course_data["today"] = {day: [0] * HOURS_PER_DAY for day in WEEKDAY_KEYS_EN}
        course_data["activity_type_counts"]["today"] = {}
        course_data["verb_counts"]["today"] = {}
        course_data["views"]["today"] = 0
        course_data["today_date"] = today_iso
def process_statement(results_cache: WriteBehindResultsCache, stmt: dict,
                      engagement_types: list[str], filters: list[dict]):
    """
    Verarbeitet Statements pro Kurs. Verb-Nutzung (verb_counts) wird fuer
    ALLE Verben gezaehlt, unabhaengig vom Verb - die restliche Auswertung
    (Modulnutzung, Heatmap, Zugriffsfenster) bleibt wie bisher auf
    'accessed' + bekannte Aktivitaetstypen beschraenkt.
    """
    if not passes_filters(stmt, filters):
        return
    course_id = extract_course_id(stmt)
    if not course_id:
        return
    timestamp = datetime.fromisoformat(stmt["timestamp"].replace("Z", "+00:00")).astimezone(timezone.utc)
    today = datetime.now(timezone.utc)
    age_days = (today.date() - timestamp.date()).days
    sem = semester_key(timestamp.date())
    course_key = f"course_{course_id}"
    course_data = results_cache.get(course_key)
    course_data = ensure_course_data_shape(course_data) if course_data else empty_course_data()
    reset_daily_windows_if_needed(course_data, today)

    # --- Verb-Nutzung, je Zeitfenster (alle Verben, siehe Docstring) ---
    verb_short = stmt.get("verb", {}).get("id", "").split("/")[-1] or "unbekannt"
    verb_counts = course_data["verb_counts"]
    verb_counts["total"][verb_short] = verb_counts["total"].get(verb_short, 0) + 1
    if age_days == 0:
        verb_counts["today"][verb_short] = verb_counts["today"].get(verb_short, 0) + 1
    if age_days == 1:
        verb_counts["yesterday"][verb_short] = verb_counts["yesterday"].get(verb_short, 0) + 1
    if age_days <= 7:
        verb_counts["last_7_days"][verb_short] = verb_counts["last_7_days"].get(verb_short, 0) + 1
    if age_days <= 30:
        verb_counts["last_30_days"][verb_short] = verb_counts["last_30_days"].get(verb_short, 0) + 1
    if age_days <= 365:
        verb_counts["last_365_days"][verb_short] = verb_counts["last_365_days"].get(verb_short, 0) + 1
    sem_verbs = verb_counts.setdefault(sem, {})
    sem_verbs[verb_short] = sem_verbs.get(verb_short, 0) + 1
    results_cache.put(course_key, course_data)
    processed_objects = {PROCESSED_OBJECT_KEY: [course_id]}

    if not is_engagement_event(stmt, engagement_types):
        return processed_objects

    obj_type = stmt.get("object", {}).get("definition", {}).get("type", "")
    activity_type_counter[obj_type] = activity_type_counter.get(obj_type, 0) + 1
    # --- Modulnutzung nach Aktivitätstyp, je Zeitfenster ---
    short_type = obj_type.split("/")[-1]
    type_counts = course_data["activity_type_counts"]
    type_counts["total"][short_type] = type_counts["total"].get(short_type, 0) + 1
    if age_days == 0:
        type_counts["today"][short_type] = type_counts["today"].get(short_type, 0) + 1
    if age_days == 1:
        type_counts["yesterday"][short_type] = type_counts["yesterday"].get(short_type, 0) + 1
    if age_days <= 7:
        type_counts["last_7_days"][short_type] = type_counts["last_7_days"].get(short_type, 0) + 1
    if age_days <= 30:
        type_counts["last_30_days"][short_type] = type_counts["last_30_days"].get(short_type, 0) + 1
    if age_days <= 365:
        type_counts["last_365_days"][short_type] = type_counts["last_365_days"].get(short_type, 0) + 1
    sem_types = type_counts.setdefault(sem, {})
    sem_types[short_type] = sem_types.get(short_type, 0) + 1
    # --- Aktivitätsfenster ---
    course_data["views"]["since_course_begin"] += 1
    if age_days == 0:
        course_data["views"]["today"] += 1
    if age_days == 1:
        course_data["views"]["yesterday"] += 1
    if age_days <= 7:
        course_data["views"]["last_7_days"] += 1
    # --- Tageszeit-Verteilung ---
    hour = timestamp.hour
    course_data["activity_by_hour"][hour] += 1
    # --- Wochentag-Verteilung (0=Mo, 6=So) ---
    weekday = timestamp.weekday()
    course_data["activity_by_weekday"][weekday] += 1
    # --- Wochentag × Stunde (für Heatmap-Darstellung) ---
    course_data["activity_heatmap"][weekday][hour] += 1
    # --- Wochentag × Stunde je Zeitfenster (ActivityTimeOverviewComponent) ---
    weekday_key = WEEKDAY_KEYS_EN[weekday]
    course_data["total"][weekday_key][hour] += 1
    if age_days == 0:
        course_data["today"][weekday_key][hour] += 1
    if age_days == 1:
        course_data["yesterday"][weekday_key][hour] += 1
    if age_days <= 7:
        course_data["last_7_days"][weekday_key][hour] += 1
    if age_days <= 30:
        course_data["last_30_days"][weekday_key][hour] += 1
    if age_days <= 365:
        course_data["last_365_days"][weekday_key][hour] += 1
    sem_heatmap = course_data.setdefault(sem, {day: [0] * HOURS_PER_DAY for day in WEEKDAY_KEYS_EN})
    sem_heatmap[weekday_key][hour] += 1
    # --- Letzter Zeitstempel ---
    ts_iso = timestamp.isoformat()
    if not course_data["last_seen"] or ts_iso > course_data["last_seen"]:
        course_data["last_seen"] = ts_iso
    # --- Derived metrics (laufend aktualisiert) ---
    by_hour = course_data["activity_by_hour"]
    by_day = course_data["activity_by_weekday"]
    total = course_data["views"]["since_course_begin"]
    course_data["peak_hour"] = by_hour.index(max(by_hour))
    course_data["peak_weekday"] = WEEKDAY_NAMES[by_day.index(max(by_day))]
    weekend_views = by_day[5] + by_day[6]  # Sa + So
    course_data["weekend_activity_pct"] = round(weekend_views / total * 100, 1) if total else 0.0
    daytime_views = sum(by_hour[8:18])   # 08–17 Uhr
    evening_views = sum(by_hour[18:24])  # 18–23 Uhr
    course_data["evening_vs_daytime_ratio"] = (
        round(evening_views / daytime_views, 2) if daytime_views else None
    )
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
        # ── Local file mode ──────────────────────────────────────────────
        print(f"  Source: local file ({local_file})")
        stream_local_file(
            file_path=local_file,
            process_statement_fn=wrapped_process,
            checkpoint_threshold=CHECKPOINT_THRESHOLD,
        )
    else:
        # ── API mode (default) ───────────────────────────────────────────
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
    parser = argparse.ArgumentParser(description="Moodle Course Engagement Overview Engine")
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
                             "(for live demos). --fresh-start, if given, only applies "
                             "to the first iteration; later iterations pick up new "
                             "statements incrementally via the checkpoint.")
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
                fresh_start = False  # nur der erste Durchlauf startet ggf. neu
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
