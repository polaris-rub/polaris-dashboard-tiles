import json
from unittest import TestCase

from main import (
    ACTIVITY_LABELS, ACTIVITY_URI_PREFIX, BASE_FILTERS, COURSE_TYPE_URI, ENGAGEMENT_TYPES,
    VERB_ACCESSED_URI, build_table, empty_course_state, process_statement,
)

ROLES_KEY = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles"


def make_statement(short_type="resource", role="student", course_id="123",
                   verb=VERB_ACCESSED_URI, timestamp="2026-09-28T10:00:00Z"):
    return {
        "timestamp": timestamp,
        "context": {
            "extensions": {ROLES_KEY: role},
            "contextActivities": {"grouping": [{
                "definition": {"type": COURSE_TYPE_URI},
                "id": f"https://moodle.example.de/course/view.php?id={course_id}",
            }]},
        },
        "verb": {"id": verb},
        "object": {"definition": {"type": ACTIVITY_URI_PREFIX + short_type}},
    }


class FakeCache:
    """Ersatz fuer WriteBehindResultsCache: Ergebnisse gehen durch JSON, wie auf dem Server."""

    def __init__(self):
        self.store = {}

    def get(self, key, default=None):
        return json.loads(self.store[key]) if key in self.store else default

    def put(self, key, value):
        self.store[key] = json.dumps(value)


def run(statements):
    cache = FakeCache()
    for stmt in statements:
        process_statement(cache, stmt, BASE_FILTERS)
    return cache


def column(table, index):
    return [row[index] for row in table["content"]]


class TestCounting(TestCase):
    def test_counts_accesses_per_type(self):
        cache = run([make_statement("resource")] * 3 + [make_statement("quiz")] * 2)
        table = cache.get("course_123")
        by_type = {c["de"]: n["number"] for c, n in zip(column(table, 0), column(table, 1))}
        self.assertEqual(by_type, {"Datei": "3", "Test": "2"})

    def test_rows_sorted_by_accesses_descending(self):
        cache = run([make_statement("quiz")] + [make_statement("page")] * 4 + [make_statement("forum")] * 2)
        counts = [int(c["number"]) for c in column(cache.get("course_123"), 1)]
        self.assertEqual(counts, [4, 2, 1])

    def test_courses_are_kept_apart(self):
        cache = run([make_statement(course_id="1"), make_statement(course_id="2"), make_statement(course_id="2")])
        self.assertEqual(column(cache.get("course_1"), 1), [{"number": "1"}])
        self.assertEqual(column(cache.get("course_2"), 1), [{"number": "2"}])


class TestFilters(TestCase):
    def test_teacher_events_are_ignored(self):
        self.assertEqual(run([make_statement(role="teacher")]).store, {})

    def test_other_verbs_are_ignored(self):
        other = "https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/answered"
        self.assertEqual(run([make_statement(verb=other)]).store, {})

    def test_types_outside_the_whitelist_are_ignored(self):
        self.assertEqual(run([make_statement("course"), make_statement("quizAttempt")]).store, {})

    def test_statement_without_course_or_timestamp_is_ignored(self):
        no_course = make_statement()
        no_course["context"]["contextActivities"] = {}
        no_time = make_statement()
        del no_time["timestamp"]
        self.assertEqual(run([no_course, no_time]).store, {})

    def test_all_whitelisted_types_have_a_label(self):
        self.assertEqual(len(ENGAGEMENT_TYPES), len(ACTIVITY_LABELS))
        for de, en in ACTIVITY_LABELS.values():
            self.assertTrue(de and en)


class TestLastAccess(TestCase):
    def test_last_access_is_the_latest_day_even_if_statements_arrive_unsorted(self):
        cache = run([
            make_statement("resource", timestamp="2026-09-28T10:00:00Z"),
            make_statement("resource", timestamp="2026-10-02T08:00:00Z"),
            make_statement("resource", timestamp="2026-09-30T23:30:00Z"),
        ])
        self.assertEqual(column(cache.get("course_123"), 3), [{"date": "2026-10-02"}])

    def test_day_is_taken_in_utc(self):
        cache = run([make_statement(timestamp="2026-09-28T23:30:00-02:00")])  # = 29.09. 01:30 UTC
        self.assertEqual(column(cache.get("course_123"), 3), [{"date": "2026-09-29"}])


class TestTableContract(TestCase):
    def setUp(self):
        self.table = run([make_statement("resource")] * 3 + [make_statement("quiz")]).get("course_123")

    def test_every_row_has_one_cell_per_header(self):
        for row in self.table["content"]:
            self.assertEqual(len(row), len(self.table["headers"]))

    def test_header_content_types_match_cell_fields(self):
        fields = {"text": "de", "number": "number", "date": "date"}
        for index, header in enumerate(self.table["headers"]):
            for cell in column(self.table, index):
                self.assertIn(fields[header["content_type"]], cell)

    def test_required_top_level_fields(self):
        for key in ("created_at", "title", "headers", "content"):
            self.assertIn(key, self.table)
        self.assertEqual(set(self.table["title"]), {"de", "en"})

    def test_shares_add_up_to_100(self):
        shares = [float(c["number"]) for c in column(self.table, 2)]
        self.assertAlmostEqual(sum(shares), 100.0, delta=0.2)
        self.assertEqual(shares, [75.0, 25.0])

    def test_numbers_are_strings(self):
        for cell in column(self.table, 1) + column(self.table, 2):
            self.assertIsInstance(cell["number"], str)


class TestIncrementalRun(TestCase):
    def test_next_run_continues_from_the_stored_result(self):
        cache = run([make_statement("resource")] * 2)
        # naechster Lauf: gespeichertes Ergebnis (inkl. _state) kommt vom Server zurueck
        for stmt in [make_statement("resource"), make_statement("quiz")]:
            process_statement(cache, stmt, BASE_FILTERS)
        table = cache.get("course_123")
        self.assertEqual(table["_state"]["counts"], {"resource": 3, "quiz": 1})
        self.assertEqual(column(table, 1), [{"number": "3"}, {"number": "1"}])

    def test_result_without_state_starts_fresh(self):
        cache = FakeCache()
        cache.put("course_123", {"headers": [], "content": []})  # fremdes/altes Ergebnis ohne _state
        process_statement(cache, make_statement("page"), BASE_FILTERS)
        self.assertEqual(cache.get("course_123")["_state"]["counts"], {"page": 1})

    def test_build_table_of_empty_state_has_no_rows(self):
        self.assertEqual(build_table(empty_course_state())["content"], [])
