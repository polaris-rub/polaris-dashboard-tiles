#!/usr/bin/env python3
"""Erzeugt neutrale, vollständig erfundene Beispiel-Statements für die Engine dynexite_moodle_cohorts.

Zwei Dateien: moodle.json (Zugriffe) und dynexite.json (Zwischentest und Klausur eines Kurses).
Alle Adressen sind example.org, die Personen heißen student01 ... Die Leistung hängt (wie in jedem
Testdatensatz) mit der Moodle-Aktivität zusammen: Der Zusammenhang ist eingebaut und belegt nichts.

Aufruf: python3 erzeuge_beispieldaten.py ZIELORDNER [--seed 7] [--students 60]
"""
import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

LMS = "https://xapi.elearn.rwth-aachen.de/definitions/lms/"
ASSESS = "https://xapi.elearn.rwth-aachen.de/definitions/assessment/"
MOODLE = "https://moodle.example.org"
DYNEXITE = "https://dynexite.example.org"
COURSE_ID = "3"
UTC = timezone.utc

EXAMS = [  # (id, Name, Typ, Beginn, Maximalpunkte)
    ("bp-3-1", "Zwischentest", "self-paced exam", datetime(2026, 5, 11, 8, 0, tzinfo=UTC), 28),
    ("bp-3-2", "Klausur", "supervised exam", datetime(2026, 7, 2, 9, 0, tzinfo=UTC), 50),
]


def actor(n):
    return {"objectType": "Agent", "mbox": f"mailto:{n}-polaris-id@polaris.com"}


def moodle_statement(n, ts):
    return {
        "actor": actor(n), "timestamp": ts.isoformat(),
        "verb": {"id": LMS + "verbs/accessed"},
        "object": {"objectType": "Activity", "id": f"{MOODLE}/mod/resource/view.php?id=7",
                   "definition": {"type": LMS + "activities/resource"}},
        "context": {"platform": "Moodle",
                    "extensions": {LMS + "activities/course/extensions/roles": "student"},
                    "contextActivities": {"grouping": [{
                        "id": f"{MOODLE}/course/view.php?id={COURSE_ID}",
                        "definition": {"type": LMS + "activities/course"}}]}},
    }


def dynexite_statement(n, verb, exam, ts, score=None):
    bid, name, kind, start, maximum = exam
    stmt = {
        "actor": actor(n), "timestamp": ts.isoformat(),
        "verb": {"id": ASSESS + "verbs/" + verb},
        "object": {"objectType": "Activity", "id": f"{DYNEXITE}/blueprint-attempts/{n}-{bid}",
                   "definition": {"type": ASSESS + "activities/blueprint-attempt", "name": {"de": f"{name} (Versuch)"}}},
        "context": {"platform": "Dynexite", "contextActivities": {"grouping": [
            {"id": f"{DYNEXITE}/courses/{COURSE_ID}", "definition": {
                "type": ASSESS + "activities/course", "name": {"de": "Beispielkurs"},
                "extensions": {"https://polaris.invalid/definitions/moodle-course": f"{MOODLE}/course/view.php?id={COURSE_ID}"}}},
            {"id": f"{DYNEXITE}/blueprints/{bid}", "definition": {
                "type": ASSESS + "activities/blueprint", "name": {"de": name},
                "extensions": {ASSESS + "activities/blueprint/extensions/type": kind,
                               ASSESS + "activities/blueprint/execution/extensions/start-from": start.isoformat(),
                               ASSESS + "activities/blueprint/extensions/closed-max": maximum}}},
        ]}},
    }
    if score is not None:
        stmt["result"] = {"extensions": {ASSESS + "activities/blueprint-attempt/extensions/score-raw-closed": score}}
    return stmt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zielordner")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--students", type=int, default=60)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    first_day = datetime(2026, 3, 2, 8, 0, tzinfo=UTC)
    last_day = EXAMS[1][3] - timedelta(days=2)
    span = (last_day - first_day).days
    moodle, dynexite = [], []
    for i in range(args.students):
        n = 100 + i
        u = rng.random()                                   # Fleiß, 0 bis 1
        for _ in range(int(2 + 60 * u * u)):              # Moodle-Zugriffe im Semester
            moodle.append(moodle_statement(n, first_day + timedelta(days=rng.randrange(span), minutes=rng.randrange(600))))
        for exam in EXAMS:
            bid, name, kind, start, maximum = exam
            if rng.random() > 0.97 - 0.30 * (1 - u) ** 1.5:  # nicht angetreten
                continue
            ability = min(1.0, max(0.0, 0.55 * u + 0.45 * rng.gauss(0.55, 0.17)))
            score = round(maximum * min(1.0, max(0.0, ability + rng.gauss(0, 0.08))))
            dynexite.append(dynexite_statement(n, "started", exam, start + timedelta(minutes=rng.randrange(10))))
            dynexite.append(dynexite_statement(n, "graded", exam, start + timedelta(days=4), score))
    out = Path(args.zielordner)
    out.mkdir(parents=True, exist_ok=True)
    (out / "moodle.json").write_text(json.dumps({"statements": moodle}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "dynexite.json").write_text(json.dumps({"statements": dynexite}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(moodle)} Moodle- und {len(dynexite)} Dynexite-Statements für {args.students} Personen nach {out}")


if __name__ == "__main__":
    main()
