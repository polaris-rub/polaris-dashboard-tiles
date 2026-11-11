#!/usr/bin/env python
from datetime import datetime
import argparse
import json
import os
import time
from collections import defaultdict

from vendor.engine_utils.checkpoint_service import WriteBehindResultsCache
from vendor.engine_utils.iterative_statement_streaming import stream_statements
from vendor.engine_utils.utils import save_results
from vendor.engine_utils.result_fetcher_service import ResultFetcher

# ======================================================================
# Engine Configuration
# ======================================================================

ENGINE_NAME = "moodle_usage_time_distribution"
PROCESSED_OBJECT_KEY = "platform"
PROCESSED_OBJECTS_KEYS = [PROCESSED_OBJECT_KEY]
CHECKPOINT_THRESHOLD = 10000

# Tagesgrenzen fuer die Tag/Nacht-Einteilung (Ortszeit, siehe get_local_hour()).
DAY_START_HOUR = 6    # ab 06:00 Uhr gilt ein Zugriff als "Tag"
NIGHT_START_HOUR = 22  # ab 22:00 Uhr gilt ein Zugriff als "Nacht"

# ======================================================================
# Filter und Typdefinitionen
# ======================================================================

# Moodle xAPI URIs (siehe moodle_course_activity_overview / moodle_course_material_overview)
VERB_ACCESSED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/accessed"

# Moodle-only, optional auf Studierende beschraenkt
BASE_FILTERS = [
    {
        "key": "context.platform",
        "values": ["Moodle"]
    },
    {
        "key": "context.extensions",
        "extensions_key": "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles",
        "values": ["student"]
    }
]

WEEKDAYS_DE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


# ======================================================================
# Hilfsfunktionen
# ======================================================================

def passes_filters(stmt: dict, filters: list[dict]) -> bool:
    """Prueft, ob das Statement alle aktiven Filter erfuellt."""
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


def is_access_event(stmt: dict) -> bool:
    """True, wenn das Statement ein 'accessed'-Verb hat (= ein Besuch/View)."""
    return stmt.get("verb", {}).get("id", "") == VERB_ACCESSED_URI


def get_local_datetime(stmt: dict) -> datetime | None:
    """
    Liefert den Zeitpunkt des Statements in der im Statement enthaltenen Ortszeit.

    Bewusst KEIN astimezone(utc): Fuer die Frage "wann wird tagsueber/nachts
    zugegriffen" ist die Ortszeit der/des Nutzenden entscheidend, nicht UTC.
    """
    ts = stmt.get("timestamp")
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def classify_day_night(hour: int) -> str:
    """Ordnet eine Stunde (0-23) dem Bucket 'day' oder 'night' zu."""
    if DAY_START_HOUR <= hour < NIGHT_START_HOUR:
        return "day"
    return "night"


def sanitize_platform_key(platform: str) -> str:
    """Macht aus dem Plattform-Namen einen einfachen, sicheren Kontext-ID-Bestandteil."""
    if not platform:
        return "unknown"
    return "".join(ch if ch.isalnum() else "_" for ch in platform.lower())


def new_usage_result() -> dict:
    """Leere Ergebnisstruktur fuer eine Plattform."""
    return {
        "total_visits": 0,
        "weekday_distribution": {name: 0 for name in WEEKDAYS_DE},
        "hourly_distribution": [0] * 24,
        "day_night": {"day": 0, "night": 0, "day_share": 0.0},
        "busiest_weekday": None,
        "busiest_hour": None,
        "last_updated": None,
    }


def recompute_derived_fields(data: dict) -> None:
    """Aktualisiert busiest_weekday / busiest_hour / day_share nach jedem Update."""
    weekday_dist = data["weekday_distribution"]
    if any(weekday_dist.values()):
        data["busiest_weekday"] = max(weekday_dist, key=weekday_dist.get)

    hourly_dist = data["hourly_distribution"]
    if any(hourly_dist):
        data["busiest_hour"] = max(range(24), key=lambda h: hourly_dist[h])

    day_night = data["day_night"]
    total = day_night["day"] + day_night["night"]
    day_night["day_share"] = round(day_night["day"] / total, 4) if total else 0.0


# ======================================================================
# Engine-Logik
# ======================================================================

def process_statement(results_cache: WriteBehindResultsCache, stmt: dict, filters: list[dict]) -> dict[str, list[str]] | None:
    """Verarbeitet ein einzelnes 'accessed'-Statement in die Zeit-/Wochentagsverteilung."""

    if not passes_filters(stmt, filters):
        return None

    if not is_access_event(stmt):
        return None

    local_dt = get_local_datetime(stmt)
    if local_dt is None:
        return None

    platform = stmt.get("context", {}).get("platform", "unknown")
    platform_key = sanitize_platform_key(platform)
    context_id = f"platform_{platform_key}_usage_time"

    data = results_cache.get(context_id, None) or new_usage_result()

    weekday_name = WEEKDAYS_DE[local_dt.weekday()]
    hour = local_dt.hour
    bucket = classify_day_night(hour)

    data["total_visits"] += 1
    data["weekday_distribution"][weekday_name] += 1
    data["hourly_distribution"][hour] += 1
    data["day_night"][bucket] += 1
    data["last_updated"] = datetime.now().astimezone().isoformat()

    recompute_derived_fields(data)

    results_cache.put(context_id, data)

    return {PROCESSED_OBJECT_KEY: [platform_key]}


def reset_server_data(api_url: str, analytics_token: str):
    """
    Setzt die serverseitigen Ergebnisse dieser Engine zurueck:
      1. Laedt den zentralen Checkpoint der Engine.
      2. Ermittelt alle bekannten Plattform-Keys aus checkpoint["platform"].
      3. Sendet fuer jeden Plattform-Kontext ein leeres Ergebnis.
      4. Leert den zentralen Checkpoint selbst.

    Beim naechsten Lauf berechnet die Engine alle Ergebnisse neu.
    """
    print("\n!!! SERVER RESET MODE ENABLED !!!")
    print(f"Engine: {ENGINE_NAME}")
    print("Dies loescht ALLE Plattform-Ergebnisse und den zentralen Checkpoint.\n")

    confirm = input("Wirklich ALLE Plattformen fuer diese Engine zuruecksetzen? [y/N]: ").strip().lower()
    if confirm not in ("y", "yes"):
        print("[ABBRUCH] Server-Reset abgebrochen.")
        return

    try:
        fetcher = ResultFetcher(api_url, analytics_token, ENGINE_NAME)
        checkpoint = fetcher.get("central_checkpoint", {}) or {}

        platform_entries = checkpoint.get(PROCESSED_OBJECT_KEY, {}) or {}
        platform_keys = list(platform_entries.keys())

        print(f"[INFO] {len(platform_keys)} Plattform(en) im zentralen Checkpoint gefunden.")

        for key in platform_keys:
            context_id = f"platform_{key}_usage_time"
            payload = {"result": {}, "context_id": context_id}
            save_results(api_url, analytics_token, payload)
            print(f"[OK] Kontext geleert: {context_id}")

        save_results(api_url, analytics_token, {"result": {}, "context_id": "central_checkpoint"})
        print("[OK] Kontext geleert: central_checkpoint")

        print("\n[ERFOLG] Server-Reset fuer alle Plattformen abgeschlossen.\n")

    except Exception as e:
        print(f"[FEHLER] Server-Reset fehlgeschlagen: {e}")


def stream_local_file(file_path: str, process_statement_fn,
                      checkpoint_threshold: int = CHECKPOINT_THRESHOLD):
    """
    Reads xAPI statements from a local JSON file and writes all results
    as JSON files into the same directory — no API calls are made.
    The file must contain either:
      - a JSON array of statement objects: [ {...}, {...}, ... ]
      - a JSON object with a "statements" key:  { "statements": [ {...}, ... ] }
    Output files are written next to the input file:
      result_<context_id>.json   (one per platform + one central_checkpoint)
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
# Main entry point
# ======================================================================

def main(analytics_token: str, api_url: str,
         include_non_students: bool = False,
         fresh_start: bool = False,
         reset_server: bool = False,
         local_file: str | None = None):
    """Haupteinstiegspunkt der Engine. Unterstuetzt Normalbetrieb, lokalen Testmodus oder Reset-Modus."""

    if reset_server:
        reset_server_data(api_url, analytics_token)
        return

    start = time.time()

    filters = [f for f in BASE_FILTERS if f["key"] != "context.extensions"] if include_non_students else BASE_FILTERS.copy()
    if include_non_students:
        print("  Beziehe auch Nicht-Studierenden-Events mit ein.")
    else:
        print("  Beschraenke Analyse auf Events mit Rolle 'student'.")

    def wrapped_process(results_cache, stmt):
        return process_statement(results_cache, stmt, filters)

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

    elapsed = time.time() - start
    print(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')} Elapsed time: {elapsed:.2f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Moodle Usage Time Distribution Engine")
    parser.add_argument("analytics_token", nargs="?", default=os.environ.get("ANALYTICS_TOKEN"),
                        help="Analytics token for the API (default: env ANALYTICS_TOKEN)")
    parser.add_argument("api_url", nargs="?", default=os.environ.get("POLARIS_URL"),
                        help="Base API URL (default: env POLARIS_URL)")
    parser.add_argument("--include-non-students", action="store_true", help="Include events from non-student roles")
    parser.add_argument("--fresh-start", action="store_true", help="Start processing from scratch")
    parser.add_argument("--reset-server", action="store_true", help="Clear server-side results and checkpoints")
    parser.add_argument("--local-file", metavar="PATH",
                        help="Path to a local JSON file with xAPI statements "
                             "(array or {\"statements\": [...]}). "
                             "If set, the API is not queried for statements.")
    args = parser.parse_args()
    if not (args.analytics_token and args.api_url):
        parser.error("analytics_token and api_url are required "
                     "(as arguments or via the environment variables ANALYTICS_TOKEN and POLARIS_URL)")

    main(args.analytics_token, args.api_url,
         include_non_students=args.include_non_students,
         fresh_start=args.fresh_start,
         reset_server=args.reset_server,
         local_file=args.local_file)
