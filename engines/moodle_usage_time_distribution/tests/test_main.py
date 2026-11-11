import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import main


def make_statement(platform="Moodle", role="student", verb=main.VERB_ACCESSED_URI, timestamp="2025-10-29T14:30:00+01:00"):
    return {
        "timestamp": timestamp,
        "verb": {"id": verb},
        "context": {
            "platform": platform,
            "extensions": {
                "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles": role
            }
        }
    }


class TestFilters(unittest.TestCase):
    def test_passes_filters_accepts_moodle_student(self):
        stmt = make_statement()
        self.assertTrue(main.passes_filters(stmt, main.BASE_FILTERS))

    def test_passes_filters_rejects_other_platform(self):
        stmt = make_statement(platform="ILIAS")
        self.assertFalse(main.passes_filters(stmt, main.BASE_FILTERS))

    def test_passes_filters_rejects_non_student_role_by_default(self):
        stmt = make_statement(role="teacher")
        self.assertFalse(main.passes_filters(stmt, main.BASE_FILTERS))

    def test_passes_filters_ignores_role_when_include_non_students(self):
        stmt = make_statement(role="teacher")
        filters = [f for f in main.BASE_FILTERS if f["key"] != "context.extensions"]
        self.assertTrue(main.passes_filters(stmt, filters))

    def test_is_access_event(self):
        self.assertTrue(main.is_access_event(make_statement(verb=main.VERB_ACCESSED_URI)))
        self.assertFalse(main.is_access_event(make_statement(verb="https://example.org/verbs/answered")))


class TestTimeClassification(unittest.TestCase):
    def test_get_local_datetime_keeps_original_offset(self):
        stmt = make_statement(timestamp="2025-10-29T14:30:00+01:00")
        dt = main.get_local_datetime(stmt)
        self.assertEqual(dt.hour, 14)
        self.assertEqual(dt.weekday(), 2)  # Mittwoch

    def test_get_local_datetime_handles_zulu_suffix(self):
        stmt = make_statement(timestamp="2025-10-29T14:30:00Z")
        dt = main.get_local_datetime(stmt)
        self.assertIsNotNone(dt)

    def test_get_local_datetime_returns_none_on_bad_input(self):
        stmt = make_statement(timestamp="not-a-timestamp")
        self.assertIsNone(main.get_local_datetime(stmt))

    def test_classify_day_night_boundaries(self):
        self.assertEqual(main.classify_day_night(main.DAY_START_HOUR), "day")
        self.assertEqual(main.classify_day_night(main.DAY_START_HOUR - 1), "night")
        self.assertEqual(main.classify_day_night(main.NIGHT_START_HOUR - 1), "day")
        self.assertEqual(main.classify_day_night(main.NIGHT_START_HOUR), "night")
        self.assertEqual(main.classify_day_night(3), "night")


class TestSanitizePlatformKey(unittest.TestCase):
    def test_sanitize_normal_name(self):
        self.assertEqual(main.sanitize_platform_key("Moodle"), "moodle")

    def test_sanitize_replaces_special_chars(self):
        self.assertEqual(main.sanitize_platform_key("Moodle HS-Beispiel!"), "moodle_hs_beispiel_")

    def test_sanitize_empty_platform(self):
        self.assertEqual(main.sanitize_platform_key(""), "unknown")


class TestAggregation(unittest.TestCase):
    def test_recompute_derived_fields_picks_max_bucket(self):
        data = main.new_usage_result()
        data["weekday_distribution"]["Mittwoch"] = 5
        data["weekday_distribution"]["Montag"] = 2
        data["hourly_distribution"][14] = 9
        data["hourly_distribution"][8] = 3
        data["day_night"] = {"day": 12, "night": 4, "day_share": 0.0}

        main.recompute_derived_fields(data)

        self.assertEqual(data["busiest_weekday"], "Mittwoch")
        self.assertEqual(data["busiest_hour"], 14)
        self.assertAlmostEqual(data["day_night"]["day_share"], 0.75)

    def test_recompute_derived_fields_handles_empty_data(self):
        data = main.new_usage_result()
        main.recompute_derived_fields(data)
        self.assertIsNone(data["busiest_weekday"])
        self.assertIsNone(data["busiest_hour"])
        self.assertEqual(data["day_night"]["day_share"], 0.0)

    def test_process_statement_updates_cache_and_returns_platform(self):
        cache = {}

        class DummyCache:
            def get(self, key, default=None):
                return cache.get(key, default)

            def put(self, key, value):
                cache[key] = value

        stmt = make_statement(timestamp="2025-10-29T14:30:00+01:00")
        result = main.process_statement(DummyCache(), stmt, main.BASE_FILTERS)

        self.assertEqual(result, {"platform": ["moodle"]})
        stored = cache["platform_moodle_usage_time"]
        self.assertEqual(stored["total_visits"], 1)
        self.assertEqual(stored["weekday_distribution"]["Mittwoch"], 1)
        self.assertEqual(stored["hourly_distribution"][14], 1)
        self.assertEqual(stored["day_night"]["day"], 1)

    def test_process_statement_returns_none_for_filtered_out_statement(self):
        class DummyCache:
            def get(self, key, default=None):
                return default

            def put(self, key, value):
                raise AssertionError("put() sollte fuer gefilterte Statements nicht aufgerufen werden")

        stmt = make_statement(platform="ILIAS")
        result = main.process_statement(DummyCache(), stmt, main.BASE_FILTERS)
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
