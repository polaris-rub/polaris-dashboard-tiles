#!/usr/bin/env python
"""
Dynexite + Moodle: Kohortenvergleich.

Verknuepft pro Studierendem (pseudonymisierter Actor) die Moodle-Aktivitaet mit den
Pruefungsergebnissen aus Dynexite und teilt die Studierenden eines Kurses nach ihrer Moodle-Aktivitaet
vor der Klausur in drei gleich grosse Gruppen (Terzile). Je Gruppe: durchschnittliches Klausurergebnis,
Anteil bestanden, Anteil nicht angetreten, Zwischentest-Durchschnitt. Dazu je Person ein anonymer Punkt
(Moodle-Aktivitaet, Klausur, Zwischentest) fuer das Streudiagramm.

Zwei Ergebnis-Kontexte je Kurs:
  state_<id>   interner Zustand je Studierendem (Moodle-Tage, Pruefungsergebnisse), nicht fuer die Anzeige
  course_<id>  fertige Auswertung ohne Personenbezug (Aggregate + anonyme Punkte), das liest die Kachel

Die Kurs-ID ist die Moodle-Kurs-ID. Dynexite-Statements werden ihr ueber die Extension
MOODLE_COURSE_EXT am Dynexite-Kurs zugeordnet (ANNAHME, siehe README).
"""
from datetime import date, datetime, timezone
import argparse
import json
import math
import os
import re
import time
from collections import defaultdict

from vendor.engine_utils.checkpoint_service import WriteBehindResultsCache, flush_result, load_result
from vendor.engine_utils.iterative_statement_streaming import stream_statements
from vendor.engine_utils.utils import save_results
from vendor.engine_utils.result_fetcher_service import ResultFetcher
from vendor.engine_utils import dynexite_utils as du

# ======================================================================
# Engine Configuration
# ======================================================================
ENGINE_NAME = "dynexite_moodle_cohorts"

PROCESSED_OBJECT_KEY = "course"
PROCESSED_OBJECTS_KEYS = [PROCESSED_OBJECT_KEY]
CHECKPOINT_THRESHOLD = 10000

PASS_RATIO = 0.5          # Bestehensgrenze (Anteil der erreichbaren Punkte)
MIN_COHORT_SIZE = 5       # kleinere Gruppen werden nicht ausgewiesen (keine Einzelpersonen erkennbar)
COHORT_KEYS = ("niedrig", "mittel", "hoch")

# ======================================================================
# Filters and Type Definitions
# ======================================================================
VERB_ACCESSED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/accessed"
COURSE_TYPE_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course"
ROLES_EXT = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles"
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
# ANNAHME: Der Dynexite-Kurs traegt die URL des zugehoerigen Moodle-Kurses in dieser Extension.
# Echte RWTH-Dynexite-Daten haben sie nicht (offene Frage, siehe README).
MOODLE_COURSE_EXT = "https://polaris.invalid/definitions/moodle-course"
BLUEPRINT_START_FROM_EXT = du.EXTENSION_BLUEPRINT_START_FROM_URI

# Dynexite-Kurs-/Moodle-Kurs-ID aus einer URL der Form ...?id=3
COURSE_ID_RE = re.compile(r"[?&]id=(\d+)")

# Kurse, deren state seit dem letzten finalize() veraendert wurde
DIRTY_COURSES: set[str] = set()


# ======================================================================
# Extraktion
# ======================================================================
def extract_student_id(stmt: dict) -> str | None:
    """Pseudonymer Actor: bevorzugt die mbox ohne 'mailto:' (Polaris-Pseudonym, in Moodle- und Dynexite-Statements
    gleich), sonst account.name (aeltere Testkonten). Im LRS tragen Moodle-Statements beides, Dynexite-Statements
    nur die mbox; die Verknuepfung beider Quellen klappt deshalb nur ueber die mbox."""
    actor = stmt.get("actor", {})
    mbox = actor.get("mbox")
    if mbox:
        return mbox.replace("mailto:", "")
    return actor.get("account", {}).get("name") or None


def extract_moodle_course_id(stmt: dict) -> str | None:
    grouping = stmt.get("context", {}).get("contextActivities", {}).get("grouping", [])
    for g in grouping:
        if g.get("definition", {}).get("type") == COURSE_TYPE_URI:
            match = COURSE_ID_RE.search(g.get("id", ""))
            if match:
                return match.group(1)
    return None


def extract_dynexite_moodle_course_id(stmt: dict) -> str | None:
    """Moodle-Kurs-ID, die der Dynexite-Kurs des Statements ueber MOODLE_COURSE_EXT mitbringt."""
    grouping = stmt.get("context", {}).get("contextActivities", {}).get("grouping", [])
    course = du.get_object_in_list_by_type(du.COURSE_URI, grouping)
    url = (course or {}).get("definition", {}).get("extensions", {}).get(MOODLE_COURSE_EXT, "")
    match = COURSE_ID_RE.search(url)
    return match.group(1) if match else None


def extract_blueprint(stmt: dict) -> tuple[str, dict] | None:
    """(blueprint_id, Beschreibung) aus dem grouping des Statements, None wenn nicht vorhanden."""
    grouping = stmt.get("context", {}).get("contextActivities", {}).get("grouping", [])
    bp = du.get_object_in_list_by_type(du.BLUEPRINT_URI, grouping)
    if not bp:
        return None
    definition = bp.get("definition", {})
    ext = definition.get("extensions", {})
    names = definition.get("name", {})
    return bp["id"].rstrip("/").rsplit("/", 1)[-1], {
        "name": names.get("de") or next(iter(names.values()), ""),
        "type": ext.get(du.EXTENSION_BLUEPRINT_TYPE_URI, ""),
        "start": ext.get(BLUEPRINT_START_FROM_EXT, ""),
        "max": ext.get(du.EXTENSION_BLUEPRINT_CLOSED_MAX_URI),
    }


def is_moodle_engagement(stmt: dict) -> bool:
    if stmt.get("verb", {}).get("id") != VERB_ACCESSED_URI:
        return False
    if stmt.get("object", {}).get("definition", {}).get("type") not in ENGAGEMENT_TYPES:
        return False
    return stmt.get("context", {}).get("extensions", {}).get(ROLES_EXT) == "student"


def parse_utc(ts: str) -> datetime:
    return datetime.fromisoformat(du.fix_iso_hour(ts).replace("Z", "+00:00")).astimezone(timezone.utc)


# ======================================================================
# Zustand je Kurs
# ======================================================================
def empty_state() -> dict:
    return {"blueprints": {}, "students": {}}


def ensure_state_shape(state: dict) -> dict:
    for key, default in empty_state().items():
        state.setdefault(key, default)
    return state


def student_entry(state: dict, student_id: str) -> dict:
    return state["students"].setdefault(student_id, {"days": {}, "exams": {}})


# ======================================================================
# Auswertung (reine Funktionen, ohne Zugriff auf Cache oder API)
# ======================================================================
def pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def pick_exams(blueprints: dict) -> tuple[str | None, str | None]:
    """(Klausur, Zwischentest): Klausur = spaeteste beaufsichtigte Pruefung (sonst spaeteste Pruefung),
    Zwischentest = spaeteste andere Pruefung vor der Klausur."""
    dated = {bid: bp for bid, bp in blueprints.items() if bp.get("start") and bp.get("max")}
    if not dated:
        return None, None

    def start_of(bid):
        return parse_utc(dated[bid]["start"])

    supervised = [b for b, bp in dated.items() if bp.get("type") == du.BLUEPRINT_TYPE_EXAM]
    final = max(supervised or dated, key=start_of)
    earlier = [b for b in dated if b != final and start_of(b) < start_of(final)]
    midterm = max(earlier, key=start_of) if earlier else None
    return final, midterm


def activity_before(student: dict, cutoff: date) -> int:
    return sum(n for day, n in student["days"].items() if date.fromisoformat(day) < cutoff)


def exam_pct(student: dict, blueprint_id: str, blueprint: dict) -> float | None:
    score = student["exams"].get(blueprint_id, {}).get("score")
    if score is None or not blueprint.get("max"):
        return None
    return 100.0 * score / blueprint["max"]


def compute_course_result(state: dict, now: datetime | None = None) -> dict:
    """Aggregierte Kurs-Auswertung ohne Personenbezug."""
    now = now or datetime.now(timezone.utc)
    base = {"last_updated": now.isoformat(), "n_students": len(state["students"])}
    final_id, midterm_id = pick_exams(state["blueprints"])
    if not final_id:
        return {**base, "status": "no_exam_data"}
    if len(state["students"]) < len(COHORT_KEYS) * MIN_COHORT_SIZE:
        return {**base, "status": "too_few_students"}

    final_bp = state["blueprints"][final_id]
    midterm_bp = state["blueprints"][midterm_id] if midterm_id else None
    cutoff = parse_utc(final_bp["start"]).date()
    students = state["students"]
    # Bevorzugt zaehlt die Aktivitaet vor der Klausur. Reicht sie nicht, um drei Gruppen zu bilden (z. B. weil der
    # Kurs erst nach der Pruefung Daten hat), wird mit der gesamten Aktivitaet gerechnet und das vermerkt.
    bases = (("before_exam", {sid: activity_before(s, cutoff) for sid, s in students.items()}),
             ("total", {sid: sum(s["days"].values()) for sid, s in students.items()}))
    for basis, activity in bases:
        values = sorted(activity.values())
        third = len(values) // 3
        t1, t2 = values[third - 1], values[2 * third - 1]   # obere Grenze von niedrig / mittel

        def cohort_of(count: int, t1=t1, t2=t2) -> int:
            return 0 if count <= t1 else (1 if count <= t2 else 2)

        groups = [[] for _ in COHORT_KEYS]
        for sid in students:
            groups[cohort_of(activity[sid])].append(sid)
        if all(len(g) >= MIN_COHORT_SIZE for g in groups):
            break
    else:
        return {**base, "status": "cohorts_too_small"}

    def mean(xs):
        return round(sum(xs) / len(xs)) if xs else None

    cohorts = []
    for key, sids in zip(COHORT_KEYS, groups):
        final_pcts = [p for p in (exam_pct(students[s], final_id, final_bp) for s in sids) if p is not None]
        attended = sum(1 for s in sids
                       if students[s]["exams"].get(final_id, {}).get("started")
                       or students[s]["exams"].get(final_id, {}).get("score") is not None)
        midterm_pcts = ([p for p in (exam_pct(students[s], midterm_id, midterm_bp) for s in sids) if p is not None]
                        if midterm_bp else [])
        cohorts.append({
            "key": key,
            "n": len(sids),
            "activity_min": min(activity[s] for s in sids),
            "activity_max": max(activity[s] for s in sids),
            "attended": attended,
            "final_mean_pct": mean(final_pcts),
            "passed_pct": (round(100 * sum(1 for p in final_pcts if p >= 100 * PASS_RATIO) / len(final_pcts))
                           if final_pcts else None),
            "no_show_pct": round(100 * (1 - attended / len(sids))),
            "midterm_mean_pct": mean(midterm_pcts),
        })

    points = []
    both_mid, both_final = [], []
    for sid, s in students.items():
        k = exam_pct(s, final_id, final_bp)
        if k is None:
            continue
        z = exam_pct(s, midterm_id, midterm_bp) if midterm_bp else None
        points.append({"m": activity[sid], "k": round(k, 1),
                       "z": round(z, 1) if z is not None else None, "c": cohort_of(activity[sid])})
        if z is not None:
            both_mid.append(z)
            both_final.append(k)
    points.sort(key=lambda p: (p["m"], p["k"]))   # keine Reihenfolge, aus der sich Personen ableiten lassen

    r = pearson(both_mid, both_final)
    return {
        **base,
        "status": "ok",
        "final_exam": {"id": final_id, "name": final_bp["name"], "start": final_bp["start"], "max": final_bp["max"]},
        "midterm_exam": ({"id": midterm_id, "name": midterm_bp["name"], "start": midterm_bp["start"],
                          "max": midterm_bp["max"]} if midterm_bp else None),
        "activity_basis": basis,               # "before_exam" (Aktivitaet bis zum Klausurtag) oder "total"
        "activity_cutoff": cutoff.isoformat(),
        "thresholds": {"t1": t1, "t2": t2},
        "pass_ratio": PASS_RATIO,
        "cohorts": cohorts,
        "points": points,
        "midterm_final_r": round(r, 2) if r is not None else None,
        "n_both": len(both_mid),
    }


# ======================================================================
# Statement-Verarbeitung
# ======================================================================
def state_key(course_id: str) -> str:
    return f"state_{course_id}"


def course_key(course_id: str) -> str:
    return f"course_{course_id}"


def load_state(results_cache, course_id: str) -> dict:
    state = results_cache.get(state_key(course_id))
    return ensure_state_shape(state) if state else empty_state()


def process_moodle(results_cache, stmt: dict):
    course_id = extract_moodle_course_id(stmt)
    student_id = extract_student_id(stmt)
    if not course_id or not student_id:
        return None
    day = parse_utc(stmt["timestamp"]).date().isoformat()
    state = load_state(results_cache, course_id)
    days = student_entry(state, student_id)["days"]
    days[day] = days.get(day, 0) + 1
    results_cache.put(state_key(course_id), state)
    DIRTY_COURSES.add(course_id)
    return {PROCESSED_OBJECT_KEY: [course_id]}


def process_dynexite(results_cache, stmt: dict):
    verb = stmt.get("verb", {}).get("id")
    if verb not in (du.VERB_STARTED_URI, du.GRADED_URI):
        return None
    if stmt.get("object", {}).get("definition", {}).get("type") != du.BLUEPRINT_ATTEMPT_URI:
        return None
    course_id = extract_dynexite_moodle_course_id(stmt)
    student_id = extract_student_id(stmt)
    blueprint = extract_blueprint(stmt)
    if not course_id or not student_id or not blueprint:
        return None
    blueprint_id, description = blueprint
    state = load_state(results_cache, course_id)
    state["blueprints"][blueprint_id] = description
    exam = student_entry(state, student_id)["exams"].setdefault(blueprint_id, {"started": False, "score": None})
    exam["started"] = True
    if verb == du.GRADED_URI:
        score = stmt.get("result", {}).get("extensions", {}).get(du.EXTENSION_BLUEPRINT_ATTEMPT_SCORE_RAW_CLOSED_URI)
        if score is not None:
            exam["score"] = score
    results_cache.put(state_key(course_id), state)
    DIRTY_COURSES.add(course_id)
    return {PROCESSED_OBJECT_KEY: [course_id]}


def process_statement(results_cache: WriteBehindResultsCache, stmt: dict):
    verb = stmt.get("verb", {}).get("id", "")
    if verb == VERB_ACCESSED_URI:
        if not is_moodle_engagement(stmt):
            return None
        return process_moodle(results_cache, stmt)
    return process_dynexite(results_cache, stmt)


def finalize_cache(results_cache: WriteBehindResultsCache):
    """Rechnet die Auswertung fuer alle veraenderten Kurse (einmal je Lauf, nicht je Statement)."""
    for course_id in sorted(DIRTY_COURSES):
        state = results_cache.get(state_key(course_id))
        if not state:
            continue
        results_cache.put(course_key(course_id), compute_course_result(ensure_state_shape(state)))
    DIRTY_COURSES.clear()


def finalize_api(api_url: str, analytics_token: str):
    """API-Modus: der Cache steckt im Streaming, deshalb nach dem Lauf Zustand laden, rechnen, speichern."""
    for course_id in sorted(DIRTY_COURSES):
        state = load_result(api_url, analytics_token, ENGINE_NAME, state_key(course_id))
        if not state:
            continue
        flush_result(api_url, analytics_token, course_key(course_id),
                     compute_course_result(ensure_state_shape(state)))
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Auswertung gespeichert: {course_key(course_id)}")
    DIRTY_COURSES.clear()


# ======================================================================
# Utility: Reset function (with confirmation)
# ======================================================================
def reset_server_data(api_url: str, analytics_token: str):
    print("\n!!! SERVER RESET MODE ENABLED !!!")
    print(f"Engine: {ENGINE_NAME}")
    print("This will clear ALL course results, all states and the central checkpoint.\n")
    confirm = input("Really reset ALL courses for this engine? [y/N]: ").strip().lower()
    if confirm not in ("y", "yes"):
        print("[ABORT] Server reset cancelled.")
        return
    try:
        fetcher = ResultFetcher(api_url, analytics_token, ENGINE_NAME)
        checkpoint = fetcher.get("central_checkpoint", {}) or {}
        course_ids = list((checkpoint.get(PROCESSED_OBJECT_KEY, {}) or {}).keys())
        print(f"[INFO] Found {len(course_ids)} course entries in central checkpoint.")
        for cid in course_ids:
            for context_id in (course_key(cid), state_key(cid)):
                save_results(api_url, analytics_token, {"result": {}, "context_id": context_id})
                print(f"[OK] Cleared context: {context_id}")
        save_results(api_url, analytics_token, {"result": {}, "context_id": "central_checkpoint"})
        print("[OK] Cleared context: central_checkpoint")
        print("\n[SUCCESS] Server reset completed.\n")
    except Exception as e:
        print(f"[ERROR] Server reset failed: {e}")


# ======================================================================
# Local file streaming (alternative to API)
# ======================================================================
def stream_local_file(file_path: str, process_statement_fn, finalize_fn=None,
                      checkpoint_threshold: int = CHECKPOINT_THRESHOLD):
    """Liest Statements aus einer lokalen JSON-Datei (Liste oder {"statements": [...]}; mehrere Dateien
    getrennt durch Komma) und schreibt alle Ergebnisse als result_<context_id>.json daneben."""
    paths = [p.strip() for p in file_path.split(",") if p.strip()]
    for p in paths:
        if not os.path.isfile(p):
            raise FileNotFoundError(f"Local statement file not found: {p}")
    output_dir = os.path.dirname(os.path.abspath(paths[0]))
    statements = []
    for p in paths:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Reading statements from: {p}")
        with open(p, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        statements.extend(raw if isinstance(raw, list) else raw.get("statements", []))
    # wie die API: nach Zeit sortiert (Dateien duerfen gemischt sein)
    statements.sort(key=lambda s: parse_utc(s["timestamp"]) if s.get("timestamp") else datetime.min.replace(tzinfo=timezone.utc))
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Loaded {len(statements)} statements. Results go to: {output_dir}")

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

    results_cache = WriteBehindResultsCache(500, loader=lambda cid: None, storer=store_fun)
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
    if finalize_fn:
        finalize_fn(results_cache)
    results_cache.flush_dirty_entries()
    flush_checkpoint_local(processed_statement_count, dict(processed_objects))
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Processed {processed_statement_count} statements "
          f"in {time.time() - start:.2f}s")


# ======================================================================
# Main entry point
# ======================================================================
def main(analytics_token: str, api_url: str,
         fresh_start: bool = False,
         reset_server: bool = False,
         local_file: str | None = None):
    if reset_server:
        reset_server_data(api_url, analytics_token)
        return
    start = time.time()
    if local_file:
        print(f"  Source: local file ({local_file})")
        stream_local_file(file_path=local_file, process_statement_fn=process_statement,
                          finalize_fn=finalize_cache, checkpoint_threshold=CHECKPOINT_THRESHOLD)
    else:
        print("  Source: API")
        stream_statements(
            analytics_token,
            api_url,
            fresh_start,
            PROCESSED_OBJECTS_KEYS,
            engine_name=ENGINE_NAME,
            process_statement=process_statement,
            checkpoint_threshold=CHECKPOINT_THRESHOLD,
            checkpoint_context_id="central_checkpoint"
        )
        finalize_api(api_url, analytics_token)
    print(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')} Elapsed time: {time.time() - start:.2f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Dynexite + Moodle Kohorten Engine")
    parser.add_argument("analytics_token", nargs="?", default=os.environ.get("ANALYTICS_TOKEN"),
                        help="Analytics token for the API (default: env ANALYTICS_TOKEN)")
    parser.add_argument("api_url", nargs="?", default=os.environ.get("POLARIS_URL"),
                        help="Base API URL (default: env POLARIS_URL)")
    parser.add_argument("--fresh-start", action="store_true",
                        help="Start processing from scratch (only relevant in API mode)")
    parser.add_argument("--reset-server", action="store_true",
                        help="Clear server-side results and checkpoints")
    parser.add_argument("--local-file", metavar="PATH[,PATH...]",
                        help="Local JSON file(s) with xAPI statements (array or {\"statements\": [...]}), "
                             "comma-separated for Moodle and Dynexite files. If set, the API is not queried.")
    args = parser.parse_args()
    if not (args.analytics_token and args.api_url):
        parser.error("analytics_token and api_url are required "
                     "(as arguments or via the environment variables ANALYTICS_TOKEN and POLARIS_URL)")
    main(args.analytics_token, args.api_url, fresh_start=args.fresh_start,
         reset_server=args.reset_server, local_file=args.local_file)
