from datetime import datetime, timezone
from unittest import TestCase

from main import passes_filters, extract_course_id, is_engagement_event, BASE_FILTERS, \
    ENGAGEMENT_TYPES, VERB_ACCESSED_URI, COURSE_TYPE_URI, \
    reset_daily_windows_if_needed, empty_course_data, HOURS_PER_DAY, WEEKDAY_KEYS_EN


def make_statement(platform="Moodle", role="student", obj_type=None, course_id="123"):
    return {
        "context": {
            "platform": platform,
            "extensions": {
                "https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/course/extensions/roles": role
            },
            "contextActivities": {
                "grouping": [
                    {
                        "definition": {"type": COURSE_TYPE_URI},
                        "id": f"https://moodle.example.de/course/view.php?id={course_id}"
                    }
                ]
            }
        },
        "verb": {"id": VERB_ACCESSED_URI},
        "object": {"definition": {"type": obj_type or ENGAGEMENT_TYPES[0]}},
    }


class TestPassesFilters(TestCase):
    def test_moodle_student_passes(self):
        stmt = make_statement(platform="Moodle", role="student")
        self.assertTrue(passes_filters(stmt, BASE_FILTERS))

    def test_platform_is_not_filtered(self):
        stmt = make_statement(platform="SomeOtherLMS", role="student")
        self.assertTrue(passes_filters(stmt, BASE_FILTERS))

    def test_wrong_role_is_filtered_out(self):
        stmt = make_statement(platform="Moodle", role="teacher")
        self.assertFalse(passes_filters(stmt, BASE_FILTERS))


class TestExtractCourseId(TestCase):
    def test_extracts_id_from_grouping(self):
        stmt = make_statement(course_id="10750")
        self.assertEqual(extract_course_id(stmt), "10750")

    def test_returns_none_without_grouping(self):
        stmt = make_statement()
        stmt["context"]["contextActivities"]["grouping"] = []
        self.assertIsNone(extract_course_id(stmt))


class TestIsEngagementEvent(TestCase):
    def test_accessed_known_type_counts(self):
        stmt = make_statement(obj_type=ENGAGEMENT_TYPES[0])
        self.assertTrue(is_engagement_event(stmt, ENGAGEMENT_TYPES))

    def test_unknown_type_does_not_count(self):
        stmt = make_statement(obj_type="https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/label")
        self.assertFalse(is_engagement_event(stmt, ENGAGEMENT_TYPES))


class TestResetDailyWindowsIfNeeded(TestCase):
    def _course_data_with_today_activity(self, today_date: str, views_today: int = 5) -> dict:
        course_data = empty_course_data()
        course_data["today_date"] = today_date
        course_data["today"]["monday"][10] = views_today
        course_data["views"]["today"] = views_today
        course_data["activity_type_counts"]["today"] = {"quiz": views_today}
        course_data["verb_counts"]["today"] = {"accessed": views_today}
        return course_data

    def test_same_day_does_not_reset_anything(self):
        now = datetime(2026, 7, 31, 12, 0, tzinfo=timezone.utc)
        course_data = self._course_data_with_today_activity("2026-07-31", views_today=7)
        reset_daily_windows_if_needed(course_data, now)
        self.assertEqual(course_data["views"]["today"], 7)
        self.assertEqual(course_data["today"]["monday"][10], 7)

    def test_day_rollover_moves_today_into_yesterday_not_just_wipes_it(self):
        """Regression test for the bug found 2026-07-31: 'today' and 'yesterday'
        used to be reset independently based on their own stale date markers,
        so real activity accumulated in 'today' was silently lost on a day
        change instead of becoming 'yesterday' - views.yesterday stayed 0
        forever even on days with real activity the day before."""
        now = datetime(2026, 7, 31, 0, 5, tzinfo=timezone.utc)
        course_data = self._course_data_with_today_activity("2026-07-30", views_today=211)

        reset_daily_windows_if_needed(course_data, now)

        self.assertEqual(course_data["views"]["yesterday"], 211)
        self.assertEqual(course_data["yesterday"]["monday"][10], 211)
        self.assertEqual(course_data["activity_type_counts"]["yesterday"], {"quiz": 211})
        self.assertEqual(course_data["verb_counts"]["yesterday"], {"accessed": 211})
        self.assertEqual(course_data["yesterday_date"], "2026-07-30")
        # "today" is freshly emptied for the new day
        self.assertEqual(course_data["views"]["today"], 0)
        self.assertEqual(course_data["today"]["monday"][10], 0)
        self.assertEqual(course_data["today_date"], "2026-07-31")

    def test_rollover_with_no_prior_today_data_yields_empty_yesterday(self):
        now = datetime(2026, 7, 31, 0, 5, tzinfo=timezone.utc)
        course_data = empty_course_data()  # brand new course, never processed anything
        reset_daily_windows_if_needed(course_data, now)
        self.assertEqual(course_data["views"]["yesterday"], 0)
        self.assertEqual(course_data["views"]["today"], 0)
        self.assertEqual(course_data["today_date"], "2026-07-31")

    def test_two_consecutive_rollovers_keep_only_the_immediately_prior_day(self):
        now_day1 = datetime(2026, 7, 30, 0, 5, tzinfo=timezone.utc)
        course_data = self._course_data_with_today_activity("2026-07-29", views_today=100)
        reset_daily_windows_if_needed(course_data, now_day1)
        self.assertEqual(course_data["views"]["yesterday"], 100)

        # Some real activity happens during 2026-07-30 itself
        course_data["views"]["today"] = 50
        course_data["today"]["tuesday"][14] = 50

        now_day2 = datetime(2026, 7, 31, 0, 5, tzinfo=timezone.utc)
        reset_daily_windows_if_needed(course_data, now_day2)
        # "yesterday" now reflects 2026-07-30 (50), not 2026-07-29 (100) anymore
        self.assertEqual(course_data["views"]["yesterday"], 50)
        self.assertEqual(course_data["yesterday_date"], "2026-07-30")
