"""Tests fuer process_statement (Kernberechnung) und ensure_course_data_shape.

Feste Vergangenheitsdaten (2020) haben ein bekanntes Wochentag-/Stunden-Raster und
liegen ausserhalb aller rollenden Fenster (nur "total" und Semester). Fuer
"today"/"yesterday"/"last_7_days" werden Zeitstempel relativ zu jetzt gebildet.
"""
from datetime import datetime, timedelta, timezone
from unittest import TestCase

from main import (
    process_statement, ensure_course_data_shape, empty_course_data,
    BASE_FILTERS, ENGAGEMENT_TYPES, VERB_ACCESSED_URI, COURSE_TYPE_URI,
    TIME_WINDOWS, PROCESSED_OBJECT_KEY,
)

ROLES_KEY = "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles"
ANSWERED_URI = "https://xapi.elearn.rwth-aachen.de/definitions/lms/verbs/answered"


class FakeCache:
    """Minimaler Ersatz fuer WriteBehindResultsCache (get/put)."""

    def __init__(self):
        self.data = {}

    def get(self, key):
        return self.data.get(key)

    def put(self, key, value):
        self.data[key] = value


def stmt(ts, role="student", verb=VERB_ACCESSED_URI, obj_type=None, course_id="42"):
    iso = ts if isinstance(ts, str) else ts.isoformat()
    return {
        "timestamp": iso,
        "context": {
            "platform": "Moodle",
            "extensions": {ROLES_KEY: role},
            "contextActivities": {
                "grouping": [{
                    "definition": {"type": COURSE_TYPE_URI},
                    "id": f"https://moodle.example.de/course/view.php?id={course_id}",
                }]
            },
        },
        "verb": {"id": verb},
        "object": {"definition": {"type": obj_type or ENGAGEMENT_TYPES[0]}},
    }


def run(cache, statement):
    return process_statement(cache, statement, ENGAGEMENT_TYPES, BASE_FILTERS)


# 2020-03-04 war ein Mittwoch, 2020-03-07 ein Samstag, 2020-03-08 ein Sonntag.
WED_14 = "2020-03-04T14:30:00+00:00"
WED_20 = "2020-03-04T20:00:00+00:00"
WED_10 = "2020-03-04T10:00:00+00:00"
SAT_11 = "2020-03-07T11:00:00+00:00"
SUN_11 = "2020-03-08T11:00:00+00:00"


class TestProcessStatementFiltering(TestCase):
    def test_wrong_role_is_ignored_and_writes_nothing(self):
        cache = FakeCache()
        self.assertIsNone(run(cache, stmt(WED_14, role="teacher")))
        self.assertEqual(cache.data, {})

    def test_statement_without_course_is_ignored(self):
        cache = FakeCache()
        s = stmt(WED_14)
        s["context"]["contextActivities"]["grouping"] = []
        self.assertIsNone(run(cache, s))
        self.assertEqual(cache.data, {})

    def test_result_is_stored_under_course_key(self):
        cache = FakeCache()
        result = run(cache, stmt(WED_14, course_id="777"))
        self.assertEqual(result, {PROCESSED_OBJECT_KEY: ["777"]})
        self.assertIn("course_777", cache.data)

    def test_two_courses_are_kept_separate(self):
        cache = FakeCache()
        run(cache, stmt(WED_14, course_id="1"))
        run(cache, stmt(WED_14, course_id="2"))
        run(cache, stmt(WED_20, course_id="2"))
        self.assertEqual(cache.data["course_1"]["views"]["since_course_begin"], 1)
        self.assertEqual(cache.data["course_2"]["views"]["since_course_begin"], 2)


class TestProcessStatementNonEngagement(TestCase):
    def test_other_verb_counts_in_verb_counts_but_not_in_views(self):
        cache = FakeCache()
        result = run(cache, stmt(WED_14, verb=ANSWERED_URI))
        self.assertEqual(result, {PROCESSED_OBJECT_KEY: ["42"]})
        course = cache.data["course_42"]
        self.assertEqual(course["verb_counts"]["total"], {"answered": 1})
        self.assertEqual(course["views"]["since_course_begin"], 0)
        self.assertEqual(sum(course["activity_by_hour"]), 0)
        self.assertEqual(course["peak_hour"], None)

    def test_accessed_with_unknown_object_type_is_no_engagement(self):
        cache = FakeCache()
        run(cache, stmt(WED_14, obj_type="https://example.org/unknown"))
        course = cache.data["course_42"]
        self.assertEqual(course["verb_counts"]["total"], {"accessed": 1})
        self.assertEqual(course["views"]["since_course_begin"], 0)


class TestProcessStatementDistribution(TestCase):
    def test_hour_weekday_and_heatmap_are_filled(self):
        cache = FakeCache()
        run(cache, stmt(WED_14))
        c = cache.data["course_42"]
        self.assertEqual(c["activity_by_hour"][14], 1)
        self.assertEqual(c["activity_by_weekday"][2], 1)  # Mittwoch = 2
        self.assertEqual(c["activity_heatmap"][2][14], 1)
        self.assertEqual(c["total"]["wednesday"][14], 1)
        self.assertEqual(c["views"]["since_course_begin"], 1)

    def test_peak_hour_and_peak_weekday(self):
        cache = FakeCache()
        for ts in (WED_14, WED_14, WED_20, SAT_11):
            run(cache, stmt(ts))
        c = cache.data["course_42"]
        self.assertEqual(c["peak_hour"], 14)
        self.assertEqual(c["peak_weekday"], "Wed")

    def test_old_statement_is_only_in_total_and_semester_windows(self):
        cache = FakeCache()
        run(cache, stmt(WED_14))
        c = cache.data["course_42"]
        for window in ("today", "yesterday", "last_7_days", "last_30_days", "last_365_days"):
            self.assertEqual(sum(sum(h) for h in c[window].values()), 0, window)
        self.assertEqual(sum(c["total"]["wednesday"]), 1)
        # 4. Maerz 2020 gehoert zum Sommersemester? Nein: Wintersemester 2019/2020.
        self.assertEqual(sum(c["wise2019_2020"]["wednesday"]), 1)

    def test_activity_type_is_counted_by_short_name(self):
        cache = FakeCache()
        run(cache, stmt(WED_14, obj_type=ENGAGEMENT_TYPES[0]))  # book
        run(cache, stmt(WED_14, obj_type=ENGAGEMENT_TYPES[0]))
        run(cache, stmt(WED_14, obj_type=ENGAGEMENT_TYPES[5]))  # quiz
        counts = cache.data["course_42"]["activity_type_counts"]["total"]
        self.assertEqual(counts, {"book": 2, "quiz": 1})


class TestProcessStatementDerivedMetrics(TestCase):
    def test_weekend_percentage(self):
        cache = FakeCache()
        for ts in (SAT_11, SUN_11, WED_14):
            run(cache, stmt(ts))
        self.assertEqual(cache.data["course_42"]["weekend_activity_pct"], 66.7)

    def test_weekend_percentage_is_zero_on_weekdays_only(self):
        cache = FakeCache()
        run(cache, stmt(WED_14))
        self.assertEqual(cache.data["course_42"]["weekend_activity_pct"], 0.0)

    def test_evening_vs_daytime_ratio(self):
        cache = FakeCache()
        run(cache, stmt(WED_20))  # Abend
        run(cache, stmt(WED_10))  # Tag
        self.assertEqual(cache.data["course_42"]["evening_vs_daytime_ratio"], 1.0)

    def test_evening_ratio_is_none_without_daytime_activity(self):
        cache = FakeCache()
        run(cache, stmt(WED_20))
        self.assertIsNone(cache.data["course_42"]["evening_vs_daytime_ratio"])

    def test_hour_boundaries_of_day_and_evening(self):
        cache = FakeCache()
        run(cache, stmt("2020-03-04T08:00:00+00:00"))  # erste Tagesstunde
        run(cache, stmt("2020-03-04T17:59:00+00:00"))  # letzte Tagesstunde
        run(cache, stmt("2020-03-04T18:00:00+00:00"))  # erste Abendstunde
        run(cache, stmt("2020-03-04T23:59:00+00:00"))  # letzte Abendstunde
        self.assertEqual(cache.data["course_42"]["evening_vs_daytime_ratio"], 1.0)

    def test_last_seen_keeps_the_latest_timestamp(self):
        cache = FakeCache()
        run(cache, stmt(WED_20))
        run(cache, stmt(WED_10))  # aelter, darf last_seen nicht zuruecksetzen
        self.assertEqual(cache.data["course_42"]["last_seen"], "2020-03-04T20:00:00+00:00")


class TestProcessStatementTimeParsing(TestCase):
    def test_z_suffix_is_parsed_as_utc(self):
        cache = FakeCache()
        run(cache, stmt("2020-03-04T14:30:00Z"))
        self.assertEqual(cache.data["course_42"]["activity_by_hour"][14], 1)

    def test_offset_is_converted_to_utc(self):
        cache = FakeCache()
        run(cache, stmt("2020-03-04T15:30:00+01:00"))  # = 14:30 UTC
        self.assertEqual(cache.data["course_42"]["activity_by_hour"][14], 1)


class TestProcessStatementRollingWindows(TestCase):
    def test_statement_from_now_counts_in_today_and_last_7_days(self):
        cache = FakeCache()
        run(cache, stmt(datetime.now(timezone.utc)))
        c = cache.data["course_42"]
        self.assertEqual(c["views"]["today"], 1)
        self.assertEqual(c["views"]["yesterday"], 0)
        self.assertEqual(c["views"]["last_7_days"], 1)

    def test_statement_from_yesterday_counts_in_yesterday_not_today(self):
        cache = FakeCache()
        run(cache, stmt(datetime.now(timezone.utc) - timedelta(days=1)))
        c = cache.data["course_42"]
        self.assertEqual(c["views"]["today"], 0)
        self.assertEqual(c["views"]["yesterday"], 1)
        self.assertEqual(c["views"]["last_7_days"], 1)

    def test_statement_from_20_days_ago_only_in_30_and_365_day_windows(self):
        cache = FakeCache()
        run(cache, stmt(datetime.now(timezone.utc) - timedelta(days=20)))
        c = cache.data["course_42"]
        self.assertEqual(c["views"]["last_7_days"], 0)
        self.assertEqual(sum(sum(h) for h in c["last_30_days"].values()), 1)
        self.assertEqual(sum(sum(h) for h in c["last_365_days"].values()), 1)


class TestEnsureCourseDataShape(TestCase):
    def test_missing_fields_are_backfilled(self):
        data = ensure_course_data_shape({"views": {"today": 5}})
        for key in empty_course_data():
            self.assertIn(key, data)
        self.assertEqual(data["views"], {"today": 5})  # vorhandene Werte bleiben

    def test_old_flat_activity_type_counts_are_migrated(self):
        data = ensure_course_data_shape({"activity_type_counts": {"book": 3}})
        self.assertEqual(set(data["activity_type_counts"]), set(TIME_WINDOWS))
        self.assertEqual(data["activity_type_counts"]["total"], {})

    def test_current_activity_type_counts_are_kept(self):
        current = {w: {} for w in TIME_WINDOWS}
        current["total"] = {"book": 3}
        data = ensure_course_data_shape({"activity_type_counts": current})
        self.assertEqual(data["activity_type_counts"]["total"], {"book": 3})
