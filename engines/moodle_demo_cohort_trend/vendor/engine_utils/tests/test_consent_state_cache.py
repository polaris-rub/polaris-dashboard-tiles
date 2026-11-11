import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch


import consent_state_cache as csc

class TestConsentStateCache(unittest.TestCase):
    @patch("time.time")
    def test_get_returns_cached_value_before_ttl(self, mock_time):
        mock_time.return_value = 100
        cache = csc.ConsentStateCache(capacity=2, ttl_seconds=5)
        cache.put("a", {"x": 1})

        mock_time.return_value = 104
        self.assertEqual(cache.get("a"), {"x": 1})

    @patch("time.time")
    def test_get_returns_default_after_ttl_and_removes_entry(self, mock_time):
        mock_time.return_value = 100
        cache = csc.ConsentStateCache(capacity=2, ttl_seconds=5)
        cache.put("a", {"x": 1})

        mock_time.return_value = 106
        self.assertEqual(cache.get("a", default="D"), "D")
        self.assertNotIn("a", cache._cache)

    def test_put_evicts_lru(self):
        cache = csc.ConsentStateCache(capacity=1, ttl_seconds=5)
        cache.put("a", 1)
        cache.put("b", 2)

        self.assertIsNone(cache.get("a"))
        self.assertEqual(cache.get("b"), 2)

    def test_clear_empties_cache(self):
        cache = csc.ConsentStateCache(capacity=2, ttl_seconds=5)
        cache.put("a", 1)
        cache.put("b", 2)
        cache.clear()

        self.assertIsNone(cache.get("a"))
        self.assertIsNone(cache.get("b"))


class TestConsentStateService(unittest.TestCase):
    def test_build_cache_key_with_id(self):
        service =csc.ConsentStateService("http://api", "tok")
        self.assertEqual(service._build_cache_key(verb_group_id="123"), ("id", "123"))

    def test_build_cache_key_with_group_id(self):
        service =csc.ConsentStateService("http://api", "tok")
        self.assertEqual(service._build_cache_key(group_id="course_tile"), ("group_id", "course_tile"))

    def test_build_cache_key_requires_parameter(self):
        service =csc.ConsentStateService("http://api", "tok")
        with self.assertRaises(ValueError):
            service._build_cache_key()

    def test_build_params_with_id(self):
        service =csc.ConsentStateService("http://api", "tok")
        self.assertEqual(service._build_params(verb_group_id="123"), {"id": "123"})

    def test_build_params_with_group_id(self):
        service =csc.ConsentStateService("http://api", "tok")
        self.assertEqual(service._build_params(group_id="course_tile"), {"group_id": "course_tile"})

    def test_build_params_requires_parameter(self):
        service =csc.ConsentStateService("http://api", "tok")
        with self.assertRaises(ValueError):
            service._build_params()

    def test_normalize_response_builds_pseudonym_map(self):
        service =csc.ConsentStateService("http://api", "tok")
        response = [
            {"pseudonym": "u1", "since": "2026-03-18T13:59:44.277Z"},
            {"pseudonym": "u2", "since": "2025-11-05T12:24:17.195Z"},
        ]

        result = service._normalize_response(response)

        self.assertEqual(
            result,
            {
                "u1": "2026-03-18T13:59:44.277Z",
                "u2": "2025-11-05T12:24:17.195Z",
            },
        )

    def test_normalize_response_ignores_invalid_entries(self):
        service =csc.ConsentStateService("http://api", "tok")
        response = [
            {"pseudonym": "u1", "since": "2026-03-18T13:59:44.277Z"},
            {"pseudonym": "", "since": "2025-11-05T12:24:17.195Z"},
            {"pseudonym": "u3", "since": None},
            {"foo": "bar"},
            "invalid",
        ]

        result = service._normalize_response(response)

        self.assertEqual(result, {"u1": "2026-03-18T13:59:44.277Z"})

    def test_normalize_response_rejects_non_list(self):
        service =csc.ConsentStateService("http://api", "tok")
        with self.assertRaises(ValueError):
            service._normalize_response({"pseudonym": "u1"})

    @patch("consent_state_cache.session.get")
    def test_fetch_raw_calls_endpoint_with_group_id(self, mock_get):
        fake_resp = Mock()
        fake_resp.raise_for_status = Mock()
        fake_resp.json.return_value = [{"pseudonym": "u1", "since": "2026-03-18T13:59:44.277Z"}]
        mock_get.return_value = fake_resp

        service =csc.ConsentStateService("http://api", "tok", timeout=20)
        result = service._fetch_raw(group_id="course_tile")

        mock_get.assert_called_once_with(
            "http://api/api/v1/provider/analytics-tokens/user-consents/by-verb-group",
            headers={"Authorization": "Basic tok"},
            params={"group_id": "course_tile"},
            timeout=20,
        )
        self.assertEqual(result, [{"pseudonym": "u1", "since": "2026-03-18T13:59:44.277Z"}])

    @patch("consent_state_cache.session.get")
    def test_fetch_raw_calls_endpoint_with_verb_group_id(self, mock_get):
        fake_resp = Mock()
        fake_resp.raise_for_status = Mock()
        fake_resp.json.return_value = [{"pseudonym": "u1", "since": "2026-03-18T13:59:44.277Z"}]
        mock_get.return_value = fake_resp

        service =csc.ConsentStateService("http://api", "tok", timeout=20)
        result = service._fetch_raw(verb_group_id="abc123")

        mock_get.assert_called_once_with(
            "http://api/api/v1/provider/analytics-tokens/user-consents/by-verb-group",
            headers={"Authorization": "Basic tok"},
            params={"id": "abc123"},
            timeout=20,
        )
        self.assertEqual(result, [{"pseudonym": "u1", "since": "2026-03-18T13:59:44.277Z"}])

    @patch.object(csc.ConsentStateService, "_fetch_raw")
    def test_get_consent_map_uses_cache(self, mock_fetch):
        mock_fetch.return_value = [{"pseudonym": "u1", "since": "2026-03-18T13:59:44.277Z"}]

        service =csc.ConsentStateService("http://api", "tok", ttl_seconds=5)
        first = service.get_consent_map(group_id="course_tile")
        second = service.get_consent_map(group_id="course_tile")

        self.assertEqual(first, {"u1": "2026-03-18T13:59:44.277Z"})
        self.assertEqual(second, {"u1": "2026-03-18T13:59:44.277Z"})
        mock_fetch.assert_called_once_with(verb_group_id=None, group_id="course_tile")

    @patch.object(csc.ConsentStateService, "_fetch_raw")
    def test_get_consent_map_force_refresh_bypasses_cache(self, mock_fetch):
        mock_fetch.side_effect = [
            [{"pseudonym": "u1", "since": "2026-03-18T13:59:44.277Z"}],
            [{"pseudonym": "u1", "since": "2026-03-18T14:00:00.000Z"}],
        ]

        service =csc.ConsentStateService("http://api", "tok", ttl_seconds=5)

        first = service.get_consent_map(group_id="course_tile")
        second = service.get_consent_map(group_id="course_tile", force_refresh=True)

        self.assertEqual(first, {"u1": "2026-03-18T13:59:44.277Z"})
        self.assertEqual(second, {"u1": "2026-03-18T14:00:00.000Z"})
        self.assertEqual(mock_fetch.call_count, 2)


class TestConsentChecker(unittest.TestCase):
    def setUp(self):
        self.service = Mock()
        self.checker = csc.ConsentChecker(self.service, group_id="course_tile")

    def test_normalize_timestamp_none(self):
        self.assertIsNone(self.checker._normalize_timestamp(None))

    def test_normalize_timestamp_string_zulu(self):
        result = self.checker._normalize_timestamp("2026-03-18T13:59:44.277Z")
        self.assertIsInstance(result, datetime)
        self.assertEqual(result.tzinfo, timezone.utc)

    def test_normalize_timestamp_string_with_offset(self):
        result = self.checker._normalize_timestamp("2026-03-18T14:59:44.277+01:00")
        expected = datetime(2026, 3, 18, 13, 59, 44, 277000, tzinfo=timezone.utc)
        self.assertEqual(result, expected)

    def test_normalize_timestamp_datetime_naive(self):
        dt = datetime(2026, 3, 18, 13, 59, 44)
        result = self.checker._normalize_timestamp(dt)
        self.assertEqual(result.tzinfo, timezone.utc)

    def test_normalize_timestamp_datetime_aware(self):
        dt = datetime(2026, 3, 18, 13, 59, 44, tzinfo=timezone.utc)
        result = self.checker._normalize_timestamp(dt)
        self.assertEqual(result, dt)

    def test_normalize_timestamp_unix(self):
        result = self.checker._normalize_timestamp(0)
        self.assertEqual(result, datetime(1970, 1, 1, 0, 0, 0, tzinfo=timezone.utc))

    def test_normalize_timestamp_invalid_string_returns_none(self):
        self.assertIsNone(self.checker._normalize_timestamp("not-a-date"))

    def test_get_consent_since_returns_none_when_user_missing(self):
        self.service.get_consent_map.return_value = {
            "other-user": "2026-03-18T13:59:44.277Z"
        }

        result = self.checker.get_consent_since("u1")

        self.service.get_consent_map.assert_called_once_with(group_id="course_tile")
        self.assertIsNone(result)

    def test_get_consent_since_returns_normalized_datetime(self):
        self.service.get_consent_map.return_value = {
            "u1": "2026-03-18T13:59:44.277Z"
        }

        result = self.checker.get_consent_since("u1")

        self.service.get_consent_map.assert_called_once_with(group_id="course_tile")
        self.assertEqual(result, datetime(2026, 3, 18, 13, 59, 44, 277000, tzinfo=timezone.utc))

    def test_is_consented_true_when_timestamp_after_since(self):
        self.service.get_consent_map.return_value = {
            "u1": "2026-03-18T13:59:44.277Z"
        }

        result = self.checker.is_consented("u1", "2026-03-18T14:00:00.000Z")
        self.assertTrue(result)

    def test_is_consented_true_when_timestamp_equals_since(self):
        self.service.get_consent_map.return_value = {
            "u1": "2026-03-18T13:59:44.277Z"
        }

        result = self.checker.is_consented("u1", "2026-03-18T13:59:44.277Z")
        self.assertTrue(result)

    def test_is_consented_false_when_timestamp_before_since(self):
        self.service.get_consent_map.return_value = {
            "u1": "2026-03-18T13:59:44.277Z"
        }

        result = self.checker.is_consented("u1", "2026-03-18T13:59:44.276Z")
        self.assertFalse(result)

    def test_is_consented_false_when_user_missing(self):
        self.service.get_consent_map.return_value = {}

        result = self.checker.is_consented("u1", "2026-03-18T14:00:00.000Z")
        self.assertFalse(result)

    def test_is_consented_false_when_timestamp_invalid(self):
        self.service.get_consent_map.return_value = {
            "u1": "2026-03-18T13:59:44.277Z"
        }

        result = self.checker.is_consented("u1", "not-a-date")
        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()