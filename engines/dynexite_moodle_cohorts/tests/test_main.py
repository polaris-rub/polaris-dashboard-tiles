import json
import os
import tempfile
from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch

import main
from main import (
    ENGINE_NAME, ENGAGEMENT_TYPES, ROLES_EXT, COURSE_TYPE_URI, VERB_ACCESSED_URI, MOODLE_COURSE_EXT,
    DIRTY_COURSES, MIN_COHORT_SIZE, du,
    extract_student_id, extract_moodle_course_id, extract_dynexite_moodle_course_id, extract_blueprint,
    is_moodle_engagement, pick_exams, pearson, compute_course_result, process_statement, finalize_cache,
    stream_local_file, state_key, course_key, empty_state,
)
from vendor.engine_utils.mock_write_behind_cache import MockWriteBehindCache

MIDTERM = "bp-3-1"
FINAL = "bp-3-2"
BLUEPRINTS = {
    MIDTERM: {"name": "Zwischentest", "type": du.BLUEPRINT_TYPE_ASSIGNMENT, "start": "2026-07-06T08:00:00+02:00", "max": 28},
    FINAL: {"name": "Klausur", "type": du.BLUEPRINT_TYPE_EXAM, "start": "2026-07-30T09:00:00+02:00", "max": 50},
}
NOW = datetime(2026, 8, 5, 12, 0, tzinfo=timezone.utc)


def moodle_statement(student="p1", course_id="3", ts="2026-07-10T10:00:00+00:00", role="student", verb=VERB_ACCESSED_URI,
                     obj_type=None):
    return {
        "actor": {"account": {"name": student}},
        "timestamp": ts,
        "verb": {"id": verb},
        "object": {"definition": {"type": obj_type or ENGAGEMENT_TYPES[0]}},
        "context": {
            "platform": "Moodle",
            "extensions": {ROLES_EXT: role},
            "contextActivities": {"grouping": [
                {"definition": {"type": COURSE_TYPE_URI}, "id": f"https://moodle.example.de/course/view.php?id={course_id}"}]},
        },
    }


def dynexite_statement(student="p1", verb=du.GRADED_URI, blueprint_id=FINAL, score=None, course_ref="3",
                       ts="2026-07-30T10:30:00+02:00"):
    bp = BLUEPRINTS[blueprint_id]
    course_ext = {MOODLE_COURSE_EXT: f"https://moodle.example.de/course/view.php?id={course_ref}"} if course_ref else {}
    stmt = {
        "actor": {"account": {"name": student}},
        "timestamp": ts,
        "verb": {"id": verb},
        "object": {"id": f"https://dynexite.example/blueprint-attempts/{student}-{blueprint_id}",
                   "definition": {"type": du.BLUEPRINT_ATTEMPT_URI}},
        "context": {"platform": "Dynexite", "contextActivities": {"grouping": [
            {"id": "https://dynexite.example/courses/3", "definition": {"type": du.COURSE_URI, "extensions": course_ext}},
            {"id": f"https://dynexite.example/blueprints/{blueprint_id}", "definition": {
                "type": du.BLUEPRINT_URI, "name": {"de": bp["name"]},
                "extensions": {du.EXTENSION_BLUEPRINT_TYPE_URI: bp["type"],
                               du.BLUEPRINT_START_FROM_EXT if hasattr(du, "BLUEPRINT_START_FROM_EXT")
                               else du.EXTENSION_BLUEPRINT_START_FROM_URI: bp["start"],
                               du.EXTENSION_BLUEPRINT_CLOSED_MAX_URI: bp["max"]}}},
        ]}},
    }
    if score is not None:
        stmt["result"] = {"extensions": {du.EXTENSION_BLUEPRINT_ATTEMPT_SCORE_RAW_CLOSED_URI: score}}
    return stmt


def make_state(n_students=30, final_pct=None, midterm_pct=None, no_show=()):
    """Student i hat i*3 Moodle-Ereignisse vor der Klausur (verteilt auf Tage); i*2 danach."""
    state = empty_state()
    state["blueprints"] = json.loads(json.dumps(BLUEPRINTS))
    for i in range(n_students):
        sid = f"s{i:02d}"
        days = {}
        for d in range(i * 3):
            days[f"2026-07-{1 + d % 28:02d}"] = days.get(f"2026-07-{1 + d % 28:02d}", 0) + 1
        days["2026-08-01"] = i * 2          # nach der Klausur: darf nicht zaehlen
        exams = {}
        if sid not in no_show:
            f = final_pct(i) if final_pct else 40 + 2 * i
            exams[FINAL] = {"started": True, "score": f / 100 * 50}
            if midterm_pct:
                exams[MIDTERM] = {"started": True, "score": midterm_pct(i) / 100 * 28}
        state["students"][sid] = {"days": days, "exams": exams}
    return state


class TestExtraction(TestCase):
    def test_student_id_from_account_name_or_mbox(self):
        self.assertEqual(extract_student_id({"actor": {"account": {"name": "a@b"}}}), "a@b")
        self.assertEqual(extract_student_id({"actor": {"mbox": "mailto:7-polaris-id@polaris.com"}}),
                         "7-polaris-id@polaris.com")
        self.assertIsNone(extract_student_id({"actor": {}}))

    def test_pseudonym_wins_over_account_name_so_both_sources_join(self):
        moodle = {"actor": {"account": {"name": "student01@example.org"}, "mbox": "mailto:2-polaris-id@polaris.com"}}
        dynexite = {"actor": {"mbox": "mailto:2-polaris-id@polaris.com"}}
        self.assertEqual(extract_student_id(moodle), extract_student_id(dynexite))

    def test_moodle_course_id(self):
        self.assertEqual(extract_moodle_course_id(moodle_statement(course_id="42")), "42")
        self.assertIsNone(extract_moodle_course_id({"context": {}}))

    def test_dynexite_course_id_via_moodle_extension(self):
        self.assertEqual(extract_dynexite_moodle_course_id(dynexite_statement(course_ref="5")), "5")
        self.assertIsNone(extract_dynexite_moodle_course_id(dynexite_statement(course_ref=None)))

    def test_blueprint_description(self):
        bid, bp = extract_blueprint(dynexite_statement(blueprint_id=MIDTERM))
        self.assertEqual(bid, MIDTERM)
        self.assertEqual(bp["name"], "Zwischentest")
        self.assertEqual(bp["type"], du.BLUEPRINT_TYPE_ASSIGNMENT)
        self.assertEqual(bp["max"], 28)
        self.assertEqual(bp["start"], "2026-07-06T08:00:00+02:00")

    def test_engagement_requires_student_role_and_accessed_verb(self):
        self.assertTrue(is_moodle_engagement(moodle_statement()))
        self.assertFalse(is_moodle_engagement(moodle_statement(role="teacher")))
        self.assertFalse(is_moodle_engagement(moodle_statement(verb="https://example.org/other")))
        self.assertFalse(is_moodle_engagement(moodle_statement(obj_type="https://example.org/unknown")))


class TestPickExams(TestCase):
    def test_final_is_latest_supervised_midterm_is_earlier(self):
        self.assertEqual(pick_exams(BLUEPRINTS), (FINAL, MIDTERM))

    def test_single_exam_has_no_midterm(self):
        self.assertEqual(pick_exams({FINAL: BLUEPRINTS[FINAL]}), (FINAL, None))

    def test_no_exam_without_start_or_max(self):
        self.assertEqual(pick_exams({FINAL: {**BLUEPRINTS[FINAL], "max": None}}), (None, None))
        self.assertEqual(pick_exams({}), (None, None))

    def test_supervised_wins_over_later_self_paced(self):
        later = {"name": "Uebung", "type": du.BLUEPRINT_TYPE_EXERCISE, "start": "2026-09-01T08:00:00+02:00", "max": 10}
        self.assertEqual(pick_exams({**BLUEPRINTS, "bp-x": later})[0], FINAL)


class TestPearson(TestCase):
    def test_perfect_and_degenerate(self):
        self.assertAlmostEqual(pearson([1, 2, 3, 4], [2, 4, 6, 8]), 1.0)
        self.assertAlmostEqual(pearson([1, 2, 3, 4], [8, 6, 4, 2]), -1.0)
        self.assertIsNone(pearson([1, 1, 1], [1, 2, 3]))
        self.assertIsNone(pearson([1, 2], [1, 2]))


class TestComputeCourseResult(TestCase):
    def test_status_no_exam_data(self):
        state = make_state()
        state["blueprints"] = {}
        self.assertEqual(compute_course_result(state, NOW)["status"], "no_exam_data")

    def test_status_too_few_students(self):
        self.assertEqual(compute_course_result(make_state(n_students=14), NOW)["status"], "too_few_students")

    def test_cohorts_are_ordered_by_activity_and_cover_everyone(self):
        result = compute_course_result(make_state(30, final_pct=lambda i: 30 + 2 * i), NOW)
        self.assertEqual(result["status"], "ok")
        cohorts = result["cohorts"]
        self.assertEqual([c["key"] for c in cohorts], ["niedrig", "mittel", "hoch"])
        self.assertEqual(sum(c["n"] for c in cohorts), 30)
        self.assertLess(cohorts[0]["activity_max"], cohorts[1]["activity_min"])
        self.assertLess(cohorts[1]["activity_max"], cohorts[2]["activity_min"])
        self.assertLess(cohorts[0]["final_mean_pct"], cohorts[1]["final_mean_pct"])
        self.assertLess(cohorts[1]["final_mean_pct"], cohorts[2]["final_mean_pct"])

    def test_activity_after_exam_day_is_ignored(self):
        result = compute_course_result(make_state(30), NOW)
        self.assertEqual(result["activity_cutoff"], "2026-07-30")
        # Student 29 hat 87 Ereignisse vor der Klausur und 58 danach; es zaehlen nur die 87.
        self.assertEqual(result["cohorts"][2]["activity_max"], 87)

    def test_pass_rate_and_no_show(self):
        no_show = {f"s{i:02d}" for i in range(0, 6)}          # nur die Wenig-Aktiven treten nicht an
        result = compute_course_result(
            make_state(30, final_pct=lambda i: 30 if i < 14 else 70, no_show=no_show), NOW)
        low = result["cohorts"][0]
        self.assertEqual(low["no_show_pct"], 60)               # 6 von 10
        self.assertEqual(low["passed_pct"], 0)                 # alle Angetretenen unter 50 %
        self.assertEqual(result["cohorts"][2]["passed_pct"], 100)
        self.assertEqual(result["cohorts"][2]["no_show_pct"], 0)

    def test_started_without_grade_counts_as_attended_but_not_in_mean(self):
        state = make_state(30)
        state["students"]["s29"]["exams"][FINAL] = {"started": True, "score": None}
        result = compute_course_result(state, NOW)
        self.assertEqual(result["cohorts"][2]["attended"], 10)
        self.assertEqual(len(result["points"]), 29)

    def test_midterm_mean_and_correlation(self):
        result = compute_course_result(
            make_state(30, final_pct=lambda i: 30 + 2 * i, midterm_pct=lambda i: 30 + 2 * i), NOW)
        self.assertEqual(result["midterm_exam"]["id"], MIDTERM)
        self.assertEqual(result["midterm_final_r"], 1.0)
        self.assertEqual(result["n_both"], 30)
        self.assertEqual(result["cohorts"][0]["midterm_mean_pct"], result["cohorts"][0]["final_mean_pct"])

    def test_no_midterm_gives_none(self):
        state = make_state(30)
        del state["blueprints"][MIDTERM]
        result = compute_course_result(state, NOW)
        self.assertIsNone(result["midterm_exam"])
        self.assertIsNone(result["midterm_final_r"])
        self.assertIsNone(result["cohorts"][0]["midterm_mean_pct"])

    def test_degenerate_cohorts_are_not_reported(self):
        state = make_state(30)
        for s in state["students"].values():                    # alle gleich aktiv: Terzile fallen zusammen
            s["days"] = {"2026-07-01": 5}
        self.assertEqual(compute_course_result(state, NOW)["status"], "cohorts_too_small")

    def test_activity_basis_is_before_exam_when_data_suffices(self):
        self.assertEqual(compute_course_result(make_state(30), NOW)["activity_basis"], "before_exam")

    def test_falls_back_to_total_activity_when_nothing_happened_before_the_exam(self):
        state = make_state(30)
        for i, s in enumerate(state["students"].values()):      # Aktivitaet erst nach der Klausur
            s["days"] = {"2026-08-10": i * 3}
        result = compute_course_result(state, NOW)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["activity_basis"], "total")
        self.assertEqual(result["cohorts"][2]["activity_max"], 87)

    def test_result_has_no_personal_identifiers(self):
        result = compute_course_result(make_state(30, midterm_pct=lambda i: 50), NOW)
        text = json.dumps(result)
        self.assertNotIn("s00", text)
        for p in result["points"]:
            self.assertEqual(set(p), {"m", "k", "z", "c"})


class TestProcessStatements(TestCase):
    def setUp(self):
        DIRTY_COURSES.clear()
        self.cache = MockWriteBehindCache()

    def run_all(self, statements):
        for s in statements:
            process_statement(self.cache, s)
        finalize_cache(self.cache)

    def test_moodle_statement_counts_per_day(self):
        self.run_all([moodle_statement("a", ts="2026-07-10T10:00:00+00:00"),
                      moodle_statement("a", ts="2026-07-10T11:00:00+00:00"),
                      moodle_statement("a", ts="2026-07-11T11:00:00+00:00")])
        state = self.cache._store[state_key("3")]
        self.assertEqual(state["students"]["a"]["days"], {"2026-07-10": 2, "2026-07-11": 1})

    def test_teacher_and_other_verbs_are_ignored(self):
        self.run_all([moodle_statement("a", role="teacher"), moodle_statement("b", verb="https://example.org/x")])
        self.assertNotIn(state_key("3"), self.cache._store)

    def test_dynexite_started_then_graded(self):
        self.run_all([dynexite_statement("a", verb=du.VERB_STARTED_URI),
                      dynexite_statement("a", verb=du.GRADED_URI, score=40)])
        exam = self.cache._store[state_key("3")]["students"]["a"]["exams"][FINAL]
        self.assertEqual(exam, {"started": True, "score": 40})
        self.assertEqual(self.cache._store[state_key("3")]["blueprints"][FINAL]["max"], 50)

    def test_dynexite_without_moodle_course_extension_is_ignored(self):
        self.run_all([dynexite_statement("a", course_ref=None, score=40)])
        self.assertNotIn(state_key("3"), self.cache._store)

    def test_item_level_statements_are_ignored(self):
        item = dynexite_statement("a", score=3)
        item["object"]["definition"]["type"] = du.ITEM_ATTEMPT_URI
        self.run_all([item])
        self.assertNotIn(state_key("3"), self.cache._store)

    def test_finalize_writes_course_result_for_dirty_courses_only(self):
        self.run_all([moodle_statement("a", course_id="3"), moodle_statement("b", course_id="9")])
        self.assertIn(course_key("3"), self.cache._store)
        self.assertEqual(self.cache._store[course_key("3")]["status"], "no_exam_data")
        self.assertEqual(len(DIRTY_COURSES), 0)
        before = self.cache.put.call_count
        finalize_cache(self.cache)                              # nichts veraendert: nichts zu tun
        self.assertEqual(self.cache.put.call_count, before)


class TestLocalFileRun(TestCase):
    def test_end_to_end_moodle_and_dynexite_files(self):
        DIRTY_COURSES.clear()
        moodle, dynexite = [], []
        for i in range(30):
            sid = f"s{i:02d}"
            for d in range(i * 2):
                moodle.append(moodle_statement(sid, ts=f"2026-07-{1 + d % 28:02d}T10:00:00+00:00"))
            dynexite.append(dynexite_statement(sid, verb=du.VERB_STARTED_URI, ts="2026-07-30T09:05:00+02:00"))
            dynexite.append(dynexite_statement(sid, verb=du.GRADED_URI, score=15 + i, ts="2026-08-03T09:00:00+02:00"))
        with tempfile.TemporaryDirectory() as tmp:
            m_path, d_path = os.path.join(tmp, "moodle.json"), os.path.join(tmp, "dynexite.json")
            with open(m_path, "w") as fh:
                json.dump({"statements": moodle}, fh)
            with open(d_path, "w") as fh:
                json.dump(dynexite, fh)
            stream_local_file(f"{m_path},{d_path}", process_statement, finalize_fn=finalize_cache)
            def read(name):
                with open(os.path.join(tmp, name)) as fh:
                    return json.load(fh)

            result, state, checkpoint = read("result_course_3.json"), read("result_state_3.json"), \
                read("result_central_checkpoint.json")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["n_students"], 30)
        self.assertEqual(len(state["students"]), 30)
        self.assertIn("3", checkpoint["course"])
        self.assertLess(result["cohorts"][0]["final_mean_pct"], result["cohorts"][2]["final_mean_pct"])


class TestFinalizeApi(TestCase):
    def test_loads_state_computes_and_stores_course_result_only_for_dirty_courses(self):
        DIRTY_COURSES.clear()
        DIRTY_COURSES.update({"3", "9"})
        states = {state_key("3"): make_state(30)}                 # Kurs 9 hat (noch) keinen Zustand
        stored = {}
        with patch.object(main, "load_result", side_effect=lambda url, tok, engine, ctx: states.get(ctx)) as load, \
                patch.object(main, "flush_result", side_effect=lambda url, tok, ctx, res: stored.update({ctx: res})):
            main.finalize_api("http://api", "dummy-token")
        self.assertEqual(set(stored), {course_key("3")})
        self.assertEqual(stored[course_key("3")]["status"], "ok")
        self.assertEqual(load.call_args_list[0].args[2], ENGINE_NAME)
        self.assertEqual(len(DIRTY_COURSES), 0)

    def test_nothing_to_do_without_dirty_courses(self):
        DIRTY_COURSES.clear()
        with patch.object(main, "load_result") as load, patch.object(main, "flush_result") as flush:
            main.finalize_api("http://api", "dummy-token")
        load.assert_not_called()
        flush.assert_not_called()
