import time
import unittest
from unittest.mock import patch, MagicMock

from result_fetcher_service import ResultFetcherCache, ResultFetcher


class TestResultFetcherCache(unittest.TestCase):
    def test_get_hit_moves_to_end_and_returns(self):
        cache = ResultFetcherCache(capacity=2)
        # Pre-populate the private cache via name mangling
        cache._ResultFetcherCache__cache['a'] = 1
        cache._ResultFetcherCache__cache['b'] = 2

        # Access 'a', which should move it to the end
        val = cache.get('a')
        self.assertEqual(val, 1)

        # Now the order should be [('b',2),('a',1)]
        self.assertEqual(list(cache.items()), [('b', 2), ('a', 1)])

    def test_get_no_loader_returns_default(self):
        cache = ResultFetcherCache(capacity=2)
        self.assertEqual(cache.get('missing', default=0), 0)
        self.assertIsNone(cache.get('missing'))

    def test_get_loader_returns_none_returns_default(self):
        loader = MagicMock(return_value=None)
        cache = ResultFetcherCache(capacity=2, loader=loader)
        self.assertEqual(cache.get('x', default='D'), 'D')
        loader.assert_called_once_with('x')

    def test_get_loader_returns_value_caches_and_returns(self):
        loader = MagicMock(return_value=10)
        cache = ResultFetcherCache(capacity=2, loader=loader)
        v1 = cache.get('y')
        self.assertEqual(v1, 10)
        self.assertIn('y', cache.to_dict())

        # Subsequent get should be cached, no extra loader call
        loader.reset_mock()
        v2 = cache.get('y')
        loader.assert_not_called()
        self.assertEqual(v2, 10)

    def test_eviction_evicts_lru(self):
        loader = MagicMock(side_effect=lambda k: k.upper())
        cache = ResultFetcherCache(capacity=1, loader=loader)

        cache.get('a')  # caches 'A'
        self.assertIn('a', cache.to_dict())

        cache.get('b')  # should evict 'a'
        self.assertNotIn('a', cache.to_dict())
        self.assertIn('b', cache.to_dict())

    def test_items_to_dict_and_clear(self):
        loader = MagicMock(return_value=99)
        cache = ResultFetcherCache(capacity=3, loader=loader)

        cache.get('x')
        cache.get('y')
        self.assertIsInstance(cache.items(), type({}.items()))
        self.assertEqual(cache.to_dict(), {'x': 99, 'y': 99})

        cache.clear()
        self.assertEqual(cache.to_dict(), {})


class TestResultFetcher(unittest.TestCase):
    @patch('result_fetcher_service.load_result')
    def test_load_fun_calls_load_result(self, mock_load):
        mock_load.return_value = {'k': 'v'}
        rf = ResultFetcher('http://api', 'token123', 'engineX', capacity=2)

        # Direct call to load_fun
        out = rf.load_fun('ctx1')
        mock_load.assert_called_once_with('http://api', 'token123', 'engineX', 'ctx1')
        self.assertEqual(out, {'k': 'v'})

    @patch('result_fetcher_service.load_result')
    def test_get_uses_loader_and_caches(self, mock_load):
        mock_load.return_value = 123
        rf = ResultFetcher('url2', 'tok2', 'eng2', capacity=2)

        # First get calls loader
        r1 = rf.get('ctxA')
        mock_load.assert_called_once_with('url2', 'tok2', 'eng2', 'ctxA')
        self.assertEqual(r1, 123)

        # Second get is cached
        r2 = rf.get('ctxA', default='DEF')
        mock_load.assert_called_once()
        self.assertEqual(r2, 123)

    @patch('result_fetcher_service.load_result')
    def test_get_returns_default_when_loader_returns_none(self, mock_load):
        mock_load.return_value = None
        rf = ResultFetcher('u', 't', 'e', capacity=1)
        self.assertEqual(rf.get('missing', default='DEF'), 'DEF')
        self.assertIsNone(rf.get('missing'))

    def test_inheritance_and_attributes(self):
        rf = ResultFetcher('u1', 't1', 'e1', capacity=5)
        # Ensure capacity, loader binding, and attributes
        self.assertEqual(rf.capacity, 5)
        self.assertEqual(rf.api_url, 'u1')
        self.assertEqual(rf.analytics_token, 't1')
        self.assertEqual(rf.engine_name, 'e1')


if __name__ == '__main__':
    unittest.main()
