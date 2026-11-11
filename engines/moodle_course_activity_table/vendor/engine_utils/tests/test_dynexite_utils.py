import unittest
import dynexite_utils as du

class TestDynexiteUtils(unittest.TestCase):
    def test_get_object_in_list_by_type_found(self):
        lst = [
            {'definition': {'type': 'foo'}, 'value': 1},
            {'definition': {'type': 'bar'}, 'value': 2}
        ]
        result = du.get_object_in_list_by_type('bar', lst)
        self.assertIsInstance(result, dict)
        self.assertEqual(result['definition']['type'], 'bar')
        self.assertEqual(result['value'], 2)

    def test_get_object_in_list_by_type_not_found(self):
        lst = [{'definition': {'type': 'foo'}, 'value': 1}]
        result = du.get_object_in_list_by_type('baz', lst)
        self.assertIsNone(result)

    def test_transform_to_semester_wise(self):
        # October should map to WiSe same year
        self.assertEqual(du.transform_to_semester('2024-10-15T00:00:00Z'), 'WiSe 2024')
        # February should map to WiSe previous year
        self.assertEqual(du.transform_to_semester('2025-02-01T12:00:00Z'), 'WiSe 2024')

    def test_transform_to_semester_sose_and_invalid(self):
        # June should map to SoSe same year
        self.assertEqual(du.transform_to_semester('2023-06-30T23:59:59Z'), 'SoSe 2023')
        # Invalid month should raise ValueError
        with self.assertRaises(ValueError):
            du.transform_to_semester('2023-13-01T00:00:00Z')

    def test_remove_until_substring_found(self):
        url = 'https://example.com/path/to/resource'
        self.assertEqual(
            du.remove_until(url, '/path'),
            '/to/resource'
        )

    def test_remove_until_substring_not_found(self):
        url = 'https://example.com/path/to/resource'
        # Substring not found returns full URL
        self.assertEqual(
            du.remove_until(url, 'missing'),
            url
        )

    def test_iso_formatting(self):
        self.assertEqual('2025-05-07T08:55:59.146178+01:00', du.fix_iso_hour('2025-05-07T8:55:59.146178+01:00'))
        self.assertEqual('2025-05-07T18:55:59.146178+01:00', du.fix_iso_hour('2025-05-07T18:55:59.146178+01:00'))
        self.assertEqual('2025-05-07 18:55:59.146178+01:00', du.fix_iso_hour('2025-05-07 18:55:59.146178+01:00'))
        self.assertEqual('2025-05-07 08:55:59.146178+01:00', du.fix_iso_hour('2025-05-07 8:55:59.146178+01:00'))

    def test_simple_before_and_after(self):
        # ts1 earlier UTC than ts2
        self.assertTrue(du.is_before('2025-05-07T07:00:00+00:00', '2025-05-07T08:00:00+00:00'))
        self.assertFalse(du.is_before('2025-05-07T09:00:00+00:00', '2025-05-07T08:00:00+00:00'))
        # Equal timestamps => False
        self.assertFalse(du.is_before('2025-05-07T08:00:00+00:00', '2025-05-07T08:00:00+00:00'))

    def test_with_time_offsets(self):
        # '2025-05-07T09:00:00+02:00' is 07:00 UTC; vs '2025-05-07T08:00:00+00:00' is 08:00 UTC
        self.assertTrue(du.is_before('2025-05-07T09:00:00+02:00', '2025-05-07T08:00:00+00:00'))
        # Reverse: now not before
        self.assertFalse(du.is_before('2025-05-07T10:00:00+02:00', '2025-05-07T08:00:00+00:00'))

    def test_single_digit_hour_fix(self):
        # Without zero padding, 'T8:00...' should be interpreted as '08:00'
        self.assertTrue(du.is_before('2025-05-07T8:00:00+00:00', '2025-05-07T09:00:00+00:00'))
        # Reverse single-digit hour scenario
        self.assertFalse(du.is_before('2025-05-07T9:00:00+00:00', '2025-05-07T08:00:00+00:00'))

    def test_varied_formats(self):
        # With leading zero, behaves normally
        self.assertTrue(du.is_before('2025-05-07T07:05:00+00:00', '2025-05-07T07:10:00+00:00'))
        # Using space instead of 'T'
        self.assertTrue(du.is_before('2025-05-07 7:05:00+00:00', '2025-05-07 07:10:00+00:00'))


if __name__ == '__main__':
    unittest.main()
