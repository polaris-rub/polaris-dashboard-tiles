from datetime import datetime, timezone
from unittest import TestCase

from main import (
    extract_demo_account_number, persona_for, extract_course_id,
    is_engagement_event, process_statement, empty_course_data,
    VERB_ACCESSED_URI, COURSE_TYPE_URI, ENGAGEMENT_TYPES, PERSONAS,
)


def make_statement(actor_email="demo512s@example.org", course_id="4",
                    obj_type=None, verb=VERB_ACCESSED_URI,
                    timestamp="2026-07-29T10:00:00+00:00"):
    return {
        "actor": {"account": {"name": actor_email}},
        "timestamp": timestamp,
        "context": {
            "contextActivities": {
                "grouping": [
                    {
                        "definition": {"type": COURSE_TYPE_URI},
                        "id": f"https://moodle.example.org/course/view.php?id={course_id}"
                    }
                ]
            }
        },
        "verb": {"id": verb},
        "object": {"definition": {"type": obj_type or ENGAGEMENT_TYPES[0]}},
    }


class TestExtractDemoAccountNumber(TestCase):
    def test_recognizes_demo_account(self):
        stmt = make_statement(actor_email="demo512s@example.org")
        self.assertEqual(extract_demo_account_number(stmt), 512)

    def test_ignores_real_student(self):
        stmt = make_statement(actor_email="2-polaris-id@polaris.com")
        self.assertIsNone(extract_demo_account_number(stmt))

    def test_ignores_missing_actor(self):
        stmt = {"actor": {}}
        self.assertIsNone(extract_demo_account_number(stmt))

    def test_case_insensitive(self):
        stmt = make_statement(actor_email="DEMO512S@example.org")
        self.assertEqual(extract_demo_account_number(stmt), 512)


class TestPersonaFor(TestCase):
    def test_first_60_are_aktiv(self):
        self.assertEqual(persona_for(500), "aktiv")
        self.assertEqual(persona_for(559), "aktiv")

    def test_next_25_are_abfallend(self):
        self.assertEqual(persona_for(560), "abfallend")
        self.assertEqual(persona_for(584), "abfallend")

    def test_last_15_are_inaktiv(self):
        self.assertEqual(persona_for(585), "inaktiv")
        self.assertEqual(persona_for(599), "inaktiv")

    def test_matches_generator_split_exactly(self):
        counts = {"aktiv": 0, "abfallend": 0, "inaktiv": 0}
        for n in range(500, 600):
            counts[persona_for(n)] += 1
        self.assertEqual(counts, {"aktiv": 60, "abfallend": 25, "inaktiv": 15})


class TestIsEngagementEvent(TestCase):
    def test_accessed_engagement_type_counts(self):
        stmt = make_statement(obj_type=ENGAGEMENT_TYPES[0])
        self.assertTrue(is_engagement_event(stmt))

    def test_wrong_verb_is_ignored(self):
        stmt = make_statement(verb="https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/hid")
        self.assertFalse(is_engagement_event(stmt))

    def test_non_engagement_object_type_is_ignored(self):
        stmt = make_statement(obj_type="https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/lms")
        self.assertFalse(is_engagement_event(stmt))


class FakeResultsCache:
    def __init__(self):
        self.store = {}

    def get(self, key):
        return self.store.get(key)

    def put(self, key, value):
        self.store[key] = value


class TestProcessStatement(TestCase):
    def test_counts_demo_account_click_in_correct_day_and_persona(self):
        cache = FakeResultsCache()
        stmt = make_statement(actor_email="demo512s@example.org", course_id="4",
                              timestamp="2026-07-29T10:00:00+00:00")
        affected = process_statement(cache, stmt)
        self.assertEqual(affected, {"course": ["4"]})
        data = cache.get("course_4")
        self.assertEqual(data["daily"]["2026-07-29"]["aktiv"], 1)
        self.assertEqual(data["daily"]["2026-07-29"]["abfallend"], 0)

    def test_ignores_non_demo_account(self):
        cache = FakeResultsCache()
        stmt = make_statement(actor_email="2-polaris-id@polaris.com", course_id="4")
        affected = process_statement(cache, stmt)
        self.assertIsNone(affected)
        self.assertIsNone(cache.get("course_4"))

    def test_ignores_non_engagement_type(self):
        cache = FakeResultsCache()
        stmt = make_statement(actor_email="demo512s@example.org",
                              obj_type="https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/lms")
        affected = process_statement(cache, stmt)
        self.assertIsNone(affected)

    def test_accumulates_across_multiple_statements_same_day(self):
        cache = FakeResultsCache()
        for _ in range(3):
            process_statement(cache, make_statement(actor_email="demo512s@example.org",
                                                     timestamp="2026-07-29T10:00:00+00:00"))
        data = cache.get("course_4")
        self.assertEqual(data["daily"]["2026-07-29"]["aktiv"], 3)

    def test_separates_different_days(self):
        cache = FakeResultsCache()
        process_statement(cache, make_statement(actor_email="demo512s@example.org",
                                                 timestamp="2026-07-29T10:00:00+00:00"))
        process_statement(cache, make_statement(actor_email="demo512s@example.org",
                                                 timestamp="2026-07-30T10:00:00+00:00"))
        data = cache.get("course_4")
        self.assertEqual(data["daily"]["2026-07-29"]["aktiv"], 1)
        self.assertEqual(data["daily"]["2026-07-30"]["aktiv"], 1)

    def test_separates_personas_on_same_day(self):
        cache = FakeResultsCache()
        process_statement(cache, make_statement(actor_email="demo510s@example.org",  # aktiv
                                                 timestamp="2026-07-29T10:00:00+00:00"))
        process_statement(cache, make_statement(actor_email="demo570s@example.org",  # abfallend
                                                 timestamp="2026-07-29T10:00:00+00:00"))
        process_statement(cache, make_statement(actor_email="demo590s@example.org",  # inaktiv
                                                 timestamp="2026-07-29T10:00:00+00:00"))
        data = cache.get("course_4")
        self.assertEqual(data["daily"]["2026-07-29"], {"aktiv": 1, "abfallend": 1, "inaktiv": 1})

    def test_ensure_course_data_shape_backfills_missing_fields(self):
        cache = FakeResultsCache()
        cache.put("course_4", {})  # simulates an older/malformed stored result
        process_statement(cache, make_statement(actor_email="demo512s@example.org"))
        data = cache.get("course_4")
        self.assertIn("daily", data)
        self.assertIn("last_updated", data)
