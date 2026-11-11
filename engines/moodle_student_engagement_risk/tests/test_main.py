from datetime import datetime, timedelta, timezone
from unittest import TestCase

from main import (
    passes_filters, extract_course_id, extract_student_id, is_engagement_event,
    compute_student_risk, empty_student_data, BASE_FILTERS, ENGAGEMENT_TYPES,
    VERB_ACCESSED_URI, COURSE_TYPE_URI, RISK_RATIO_THRESHOLD,
)


def make_statement(platform="Moodle", role="student", obj_type=None, course_id="123",
                    student="demo001@example.org"):
    return {
        "actor": {"account": {"name": student}},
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


class TestExtractStudentId(TestCase):
    def test_extracts_account_name(self):
        stmt = make_statement(student="demo007@example.org")
        self.assertEqual(extract_student_id(stmt), "demo007@example.org")

    def test_extracts_mbox_for_consented_real_users(self):
        # Echte, eingewilligte Nutzer werden von Polaris selbst als mbox
        # pseudonymisiert, nicht als account.name (anders als unsere alten
        # Test-Accounts) - siehe TROUBLESHOOTING.md.
        stmt = make_statement()
        stmt["actor"] = {"objectType": "Agent", "mbox": "mailto:2-polaris-id@polaris.com"}
        self.assertEqual(extract_student_id(stmt), "2-polaris-id@polaris.com")

    def test_returns_none_without_account(self):
        stmt = make_statement()
        stmt["actor"] = {}
        self.assertIsNone(extract_student_id(stmt))


class TestIsEngagementEvent(TestCase):
    def test_accessed_known_type_counts(self):
        stmt = make_statement(obj_type=ENGAGEMENT_TYPES[0])
        self.assertTrue(is_engagement_event(stmt, ENGAGEMENT_TYPES))

    def test_unknown_type_does_not_count(self):
        stmt = make_statement(obj_type="https://xapi.elearn.rwth-aachen.de/definitions/lms/activities/label")
        self.assertFalse(is_engagement_event(stmt, ENGAGEMENT_TYPES))


class TestComputeStudentRisk(TestCase):
    def _student(self, weeks_ago_first_seen, total_count, recent_7_days_count, now):
        s = empty_student_data()
        s["first_seen"] = (now - timedelta(weeks=weeks_ago_first_seen)).isoformat()
        s["total_count"] = total_count
        s["recent_7_days_count"] = recent_7_days_count
        return s

    def test_new_student_not_enough_observation_is_not_flagged(self):
        now = datetime.now(timezone.utc)
        # Erst seit 1 Woche dabei, kaum Historie -> keine verlaessliche Baseline.
        s = self._student(weeks_ago_first_seen=1, total_count=1, recent_7_days_count=0, now=now)
        compute_student_risk(s, now)
        self.assertIsNone(s["baseline_per_week"])
        self.assertFalse(s["flagged"])

    def test_consistently_active_student_is_not_flagged(self):
        now = datetime.now(timezone.utc)
        # 6 Wochen dabei, war die letzten 5 Wochen im Schnitt 4x/Woche aktiv (20 aeltere Events),
        # letzte 7 Tage nochmal 4x aktiv -> Verhaeltnis ~1.0, unauffaellig.
        s = self._student(weeks_ago_first_seen=6, total_count=24, recent_7_days_count=4, now=now)
        compute_student_risk(s, now)
        self.assertIsNotNone(s["baseline_per_week"])
        self.assertFalse(s["flagged"])

    def test_dropped_off_student_is_flagged(self):
        now = datetime.now(timezone.utc)
        # 6 Wochen dabei, historisch 4x/Woche aktiv (20 aeltere Events),
        # aber in den letzten 7 Tagen komplett inaktiv -> Ratio 0, klar auffaellig.
        s = self._student(weeks_ago_first_seen=6, total_count=20, recent_7_days_count=0, now=now)
        compute_student_risk(s, now)
        self.assertEqual(s["ratio"], 0)
        self.assertTrue(s["flagged"])
        self.assertLess(s["ratio"], RISK_RATIO_THRESHOLD)

    def test_low_baseline_student_is_not_flagged_even_if_inactive(self):
        now = datetime.now(timezone.utc)
        # War historisch schon kaum aktiv (0.2x/Woche) -> zu geringe Baseline,
        # um aus weiterer Inaktivitaet ein verlaessliches Signal abzuleiten.
        s = self._student(weeks_ago_first_seen=6, total_count=1, recent_7_days_count=0, now=now)
        compute_student_risk(s, now)
        self.assertFalse(s["flagged"])
