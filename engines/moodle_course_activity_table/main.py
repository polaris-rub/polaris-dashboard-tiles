#!/usr/bin/env python
"""
Engine moodle_course_activity_table: liefert pro Kurs eine ERGEBNISTABELLE
"Zugriffe je Aktivitaetstyp" (Datenvertrag headers + content, siehe Herstellerdoku
result_table.md) - gedacht fuer die Dashboard-Kachel <polaris-result-table>
(tiles/result-table im Moodle-Plugin local_polaris_rwth).

Statt Zaehlern/Zeitfenstern wie die anderen Engines speichert sie das Ergebnis direkt als
Tabelle. Gezaehlt werden nur Zugriffe (Verb "accessed") von Studierenden auf Lernmaterialien
und Aktivitaeten, aggregiert je Aktivitaetstyp - keine Personendaten im Ergebnis.
"""
import argparse
import json
import os
import time
from collections import defaultdict
from datetime import datetime, timezone

from vendor.engine_utils.checkpoint_service import WriteBehindResultsCache
from vendor.engine_utils.iterative_statement_streaming import stream_statements
from vendor.engine_utils.utils import save_results
from vendor.engine_utils.result_fetcher_service import ResultFetcher

# ======================================================================
# Engine Configuration
# ======================================================================
# Muss exakt dem Namen des Analytics-Tokens in Polaris entsprechen.
ENGINE_NAME = "moodle_course_activity_table"

PROCESSED_OBJECT_KEY = "course"
PROCESSED_OBJECTS_KEYS = [PROCESSED_OBJECT_KEY]
CHECKPOINT_THRESHOLD = 10000

# ======================================================================
# Filters and Type Definitions
# ======================================================================
VERB_ACCESSED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/accessed"
COURSE_TYPE_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course"
ACTIVITY_URI_PREFIX = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/"

# Aktivitaetstyp (letztes URI-Segment) -> Anzeigename (de, en). Die Schluessel sind zugleich
# die Whitelist der gezaehlten Typen (Lernmaterialien + interaktive Aktivitaeten).
ACTIVITY_LABELS = {
    # Lernmaterialien
    "book": ("Buch", "Book"),
    "resource": ("Datei", "File"),
    "url": ("Link", "Link"),
    "page": ("Textseite", "Page"),
    "folder": ("Verzeichnis", "Folder"),
    # Interaktive Aktivitaeten
    "quiz": ("Test", "Quiz"),
    "assign": ("Aufgabe", "Assignment"),
    "forum": ("Forum", "Forum"),
    "lesson": ("Lektion", "Lesson"),
    "h5pactivity": ("H5P-Aktivität", "H5P activity"),
    "scorm": ("SCORM-Paket", "SCORM package"),
    "workshop": ("Workshop", "Workshop"),
    "glossary": ("Glossar", "Glossary"),
    "wiki": ("Wiki", "Wiki"),
}
ENGAGEMENT_TYPES = [ACTIVITY_URI_PREFIX + short for short in ACTIVITY_LABELS]

# Nur Studierende zaehlen (wie in den anderen Engines).
BASE_FILTERS = [
    {
        "key": "context.extensions",
        "extensions_key": "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles",
        "values": ["student"]
    }
]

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


def is_engagement_event(stmt: dict, engagement_types: list[str] = ENGAGEMENT_TYPES) -> bool:
    """True, wenn das Statement ein Zugriff auf einen gezaehlten Aktivitaetstyp ist."""
    verb = stmt.get("verb", {}).get("id", "")
    obj_type = stmt.get("object", {}).get("definition", {}).get("type", "")
    return verb == VERB_ACCESSED_URI and obj_type in engagement_types


# ======================================================================
# Ergebnistabelle
# ======================================================================
def empty_course_state() -> dict:
    """Rohzaehler je Kurs: Zugriffe und letzter Zugriffstag je Aktivitaetstyp."""
    return {"counts": {}, "last_seen": {}}


def build_table(state: dict, created_at: str | None = None) -> dict:
    """Baut aus den Rohzaehlern das Ergebnis im Tabellenformat des Herstellers.

    Der Rohzustand steht zusaetzlich unter "_state" im Ergebnis (kein Teil des Tabellenvertrags,
    die Komponente ignoriert ihn): damit rechnet die Engine beim naechsten Lauf inkrementell
    weiter, statt die Zaehler aus den Tabellenzellen zurueckzulesen.
    """
    counts = state["counts"]
    total = sum(counts.values())
    rows = []
    for short_type, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        de, en = ACTIVITY_LABELS.get(short_type, (short_type, short_type))
        share = n / total * 100 if total else 0.0
        rows.append([
            {"de": de, "en": en},
            {"number": str(n)},
            {"number": f"{share:.1f}"},
            {"date": state["last_seen"].get(short_type, "")},
        ])
    return {
        "created_at": created_at or datetime.now().isoformat(timespec="seconds"),
        "title": {"de": "Zugriffe je Aktivitätstyp", "en": "Accesses per activity type"},
        "description": {
            "de": "Zugriffe von Studierenden auf Lernmaterialien und Aktivitäten des Kurses, "
                  "zusammengefasst je Aktivitätstyp (Verb \"accessed\").",
            "en": "Accesses by students to learning materials and activities of the course, "
                  "grouped by activity type (verb \"accessed\").",
        },
        "export": "true",
        "show_border": "true",
        "sort_filter": "true",
        "headers": [
            {"de": "Aktivitätstyp", "en": "Activity type", "content_type": "text"},
            {"de": "Zugriffe", "en": "Accesses", "content_type": "number"},
            {"de": "Anteil (%)", "en": "Share (%)", "content_type": "number"},
            {"de": "Letzter Zugriff", "en": "Last access", "content_type": "date"},
        ],
        "content": rows,
        "_state": state,
    }


def process_statement(results_cache, stmt: dict, filters: list[dict]):
    """Zaehlt ein Statement in die Tabelle seines Kurses ein (falls es zaehlt)."""
    if not passes_filters(stmt, filters):
        return None
    if not is_engagement_event(stmt):
        return None
    course_id = extract_course_id(stmt)
    raw_timestamp = stmt.get("timestamp")
    if not course_id or not raw_timestamp:
        return None
    timestamp = datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00")).astimezone(timezone.utc)

    short_type = stmt["object"]["definition"]["type"].split("/")[-1]
    course_key = f"course_{course_id}"

    previous = results_cache.get(course_key)
    state = (previous or {}).get("_state") or empty_course_state()

    state["counts"][short_type] = state["counts"].get(short_type, 0) + 1
    day = timestamp.date().isoformat()  # UTC-Tag; Statements kommen nicht zwingend sortiert nach Zeit
    if day > state["last_seen"].get(short_type, ""):
        state["last_seen"][short_type] = day

    results_cache.put(course_key, build_table(state))
    return {PROCESSED_OBJECT_KEY: [course_id]}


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
        course_ids = list((checkpoint.get("course", {}) or {}).keys())
        print(f"[INFO] Found {len(course_ids)} course entries in central checkpoint.")
        for cid in course_ids:
            save_results(api_url, analytics_token, {"result": {}, "context_id": f"course_{cid}"})
            print(f"[OK] Cleared course context: course_{cid}")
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
    Liest xAPI-Statements aus einer lokalen JSON-Datei (Array oder {"statements": [...]}) und
    schreibt alle Ergebnisse als result_<context_id>.json neben die Eingabedatei - ohne API.
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"Local statement file not found: {file_path}")
    output_dir = os.path.dirname(os.path.abspath(file_path))
    with open(file_path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if isinstance(raw, list):
        statements = raw
    elif isinstance(raw, dict) and "statements" in raw:
        statements = raw["statements"]
    else:
        raise ValueError("Unsupported file format. Expected a JSON array or an object with a 'statements' key.")
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Loaded {len(statements)} statements from {file_path}")

    def store_fun(context_id: str, result: dict):
        out_path = os.path.join(output_dir, f"result_{context_id}.json")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Written: {out_path}")

    def flush_checkpoint_local(processed_statement_count, processed_objects):
        store_fun("central_checkpoint", {
            "last_object_id": None,
            "processed_statement_count": processed_statement_count,
            **processed_objects,
        })

    # Local mode: kein Nachladen vom Server - immer von vorn.
    results_cache = WriteBehindResultsCache(500, loader=lambda context_id: None, storer=store_fun)
    processed_objects = defaultdict(dict)
    processed_statement_count = 0
    current_chunk = 0
    start = time.time()
    for stmt in statements:
        affected = process_statement_fn(results_cache, stmt)
        if affected is not None:
            for obj_type, obj_ids in affected.items():
                for oid in obj_ids or []:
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
    filters = (
        [f for f in BASE_FILTERS if f["key"] != "context.extensions"]
        if include_non_students
        else BASE_FILTERS.copy()
    )
    print("  Including non-student events in analysis." if include_non_students
          else "  Restricting analysis to student role events only.")

    def wrapped_process(results_cache, stmt):
        return process_statement(results_cache, stmt, filters)

    if local_file:
        print(f"  Source: local file ({local_file})")
        stream_local_file(file_path=local_file, process_statement_fn=wrapped_process,
                          checkpoint_threshold=CHECKPOINT_THRESHOLD)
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
    print(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')} Elapsed time: {time.time() - start:.2f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Moodle Course Activity Table Engine")
    parser.add_argument("analytics_token", nargs="?", default=os.environ.get("ANALYTICS_TOKEN"),
                        help="Analytics token for the API (default: env ANALYTICS_TOKEN)")
    parser.add_argument("api_url", nargs="?", default=os.environ.get("POLARIS_URL"),
                        help="Base API URL (default: env POLARIS_URL)")
    parser.add_argument("--include-non-students", action="store_true",
                        help="Include events from non-student roles")
    parser.add_argument("--fresh-start", action="store_true",
                        help="Ignore the stored checkpoint (does NOT delete stored results, see README)")
    parser.add_argument("--reset-server", action="store_true",
                        help="Clear server-side results and checkpoints")
    parser.add_argument("--local-file", metavar="PATH",
                        help="Path to a local JSON file with xAPI statements "
                             "(array or {\"statements\": [...]}); the API is not queried for statements.")
    args = parser.parse_args()
    if not (args.analytics_token and args.api_url):
        parser.error("analytics_token and api_url are required "
                     "(as arguments or via the environment variables ANALYTICS_TOKEN and POLARIS_URL)")
    main(
        args.analytics_token,
        args.api_url,
        include_non_students=args.include_non_students,
        fresh_start=args.fresh_start,
        reset_server=args.reset_server,
        local_file=args.local_file,
    )
