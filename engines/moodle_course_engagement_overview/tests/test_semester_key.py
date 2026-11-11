from datetime import date
from unittest import TestCase

from main import semester_key


class SemesterKeyTest(TestCase):
    def test_summer_semester_boundaries(self):
        self.assertEqual(semester_key(date(2026, 4, 1)), "sose2026")
        self.assertEqual(semester_key(date(2026, 9, 30)), "sose2026")

    def test_winter_semester_spans_year_change(self):
        self.assertEqual(semester_key(date(2026, 10, 1)), "wise2026_2027")
        self.assertEqual(semester_key(date(2026, 12, 31)), "wise2026_2027")
        self.assertEqual(semester_key(date(2027, 1, 15)), "wise2026_2027")
        self.assertEqual(semester_key(date(2027, 3, 31)), "wise2026_2027")
