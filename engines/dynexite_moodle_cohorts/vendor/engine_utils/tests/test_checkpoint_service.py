import time
import unittest
from collections import defaultdict
from unittest.mock import Mock, patch

import checkpoint_service as cs
from utils import BodyTooLargeError


class TestWriteBehindResultsCache(unittest.TestCase):
    @patch('time.time')
    @patch('checkpoint_service.get_latest_engine_results')
    @patch('checkpoint_service.save_results')
    def test_default_loader_and_storer(self, mock_save, mock_get, mock_time):
        mock_time.return_value = 0
        cache = cs.WriteBehindResultsCache(capacity=2, engine_name='example_engine_name', api_url='example_api_url',
                                           analytics_token='example_analytics_token')
        mock_get.return_value = None
        res = cache.get('key', default='def')
        self.assertEqual(res, 'def')
        mock_get.assert_called_once()
        cache.put('key', {'some': 'value'})
        cache.flush_dirty_entries()
        mock_save.assert_called_once()
        self.assertEqual(cache.get('key'), {'some': 'value'})
        args, kwargs = mock_save.call_args

        # positional args
        self.assertEqual(args[0], 'example_api_url')
        self.assertEqual(args[1], 'example_analytics_token')
        self.assertEqual(args[2], {'context_id': 'key', 'result': {'some': 'value'}, 'time': 0})


    def test_get_with_loader_caches_value(self):
        loader = Mock(return_value=100)
        cache = cs.WriteBehindResultsCache(capacity=2, engine_name='example_engine_name', loader=loader)
        val1 = cache.get('key')
        loader.assert_called_once_with('key')
        self.assertEqual(val1, 100)
        loader.reset_mock()
        val2 = cache.get('key')
        loader.assert_not_called()
        self.assertEqual(val2, 100)

    def test_put_and_evict_calls_storer(self):
        storer = Mock()
        cache = cs.WriteBehindResultsCache(capacity=1, engine_name='example_engine_name', storer=storer)
        cache.put('a', 1)
        self.assertIn('a', cache.dirty_keys)
        cache.put('b', 2)
        storer.assert_called_once_with('a', 1)
        # 'a' should no longer be dirty after eviction
        self.assertNotIn('a', cache.dirty_keys)
        self.assertIn('b', cache.dirty_keys)

    def test_items_to_dict_and_clear(self):
        cache = cs.WriteBehindResultsCache(capacity=3, engine_name='example_engine_name')
        cache.put('x', 10)
        cache.put('y', 20)
        self.assertEqual(list(cache.items()), [('x', 10), ('y', 20)])
        self.assertEqual(cache.to_dict(), {'x': 10, 'y': 20})
        cache.clear()
        self.assertEqual(cache.to_dict(), {})
        self.assertFalse(cache.dirty_keys)

    def test_flush_dirty_entries_invokes_storer_for_all_dirty(self):
        storer = Mock()
        cache = cs.WriteBehindResultsCache(capacity=5, engine_name='example_engine_name', storer=storer)
        cache.put('one', 1)
        cache.put('two', 2)
        # both keys dirty and still in cache
        cache.flush_dirty_entries()
        # storer called for both entries
        calls = {call.args for call in storer.call_args_list}
        self.assertEqual(calls, {('one', 1), ('two', 2)})
        self.assertFalse(cache.dirty_keys)


class TestCheckpointServiceFunctions(unittest.TestCase):
    @patch('checkpoint_service.get_latest_engine_results')
    def test_load_checkpoint_fresh(self, mock_get):
        last_id, count, objs = cs.load_checkpoint('url', 'token', 'engine', True, ['key'])
        self.assertIsNone(last_id)
        self.assertEqual(count, 0)
        self.assertIsInstance(objs, defaultdict)
        mock_get.assert_not_called()

    @patch('checkpoint_service.get_latest_engine_results')
    def test_load_checkpoint_no_data(self, mock_get):
        mock_get.return_value = None
        last_id, count, objs = cs.load_checkpoint('url', 'token', 'engine', False, ['key'])
        mock_get.assert_called_once()
        self.assertIsNone(last_id)
        self.assertEqual(count, 0)
        self.assertIsInstance(objs, defaultdict)

    @patch('checkpoint_service.get_latest_engine_results')
    def test_load_checkpoint_with_data(self, mock_get):
        checkpoint = {'last_object_id': 'id123', 'processed_statement_count': 5, 'blueprints': {'key': {'a': 1}}}
        mock_get.return_value = checkpoint
        last_id, count, objs = cs.load_checkpoint('url', 'token', 'engine', False, ['blueprints'])
        mock_get.assert_called_once()
        self.assertEqual(last_id, 'id123')
        self.assertEqual(count, 5)
        self.assertEqual(objs, {'blueprints': {'key': {'a': 1}}})

    def test_load_checkpoint_rejects_non_list_processed_objects_keys(self):
        # processed_objects_keys must be a list, so passing a string should raise TypeError
        with self.assertRaises(TypeError):
            cs.load_checkpoint(
                api_url='url',
                analytics_token='token',
                engine_name='engine',
                fresh_start=False,
                processed_objects_keys='not-a-list',
                checkpoint_context_id='cp1'
            )

    @patch('checkpoint_service.get_latest_engine_results')
    @patch('checkpoint_service.save_results')
    def test_flush_then_load_checkpoint_consistency(self, mock_save, mock_get):
        api_url = 'url'
        token = 'token'
        last_id = 'idXYZ'
        count = 42
        objs_key = ['things', 'stuff']
        processed_objs = {'things': {'foo': {'n': 1}, 'bar': {'n': 2}}, 'stuff': {'expensive': {'n': 1}}}

        # Flush the checkpoint
        cs.flush_checkpoint(
            api_url,
            token,
            last_id,
            count,
            processed_objs,
            checkpoint_context_id='cp1'
        )
        # Capture what was sent to save_results
        mock_save.assert_called_once()
        _, _, saved_payload = mock_save.call_args[0]

        vals = {key: saved_payload['result'][key] for key in objs_key}
        # Stub load to return that exact payload
        mock_get.return_value = {
            'last_object_id': saved_payload['result']['last_object_id'],
            'processed_statement_count': saved_payload['result']['processed_statement_count'],
            **vals
        }

        # Load it back
        loaded_last, loaded_count, loaded_objs = cs.load_checkpoint(
            api_url,
            token,
            'engine',
            False,
            objs_key,
            checkpoint_context_id='cp1'
        )

        # Verify perfect round-trip
        self.assertEqual(loaded_last, last_id)
        self.assertEqual(loaded_count, count)
        self.assertEqual(loaded_objs, processed_objs)

    @patch('checkpoint_service.save_results')
    def test_flush_result_normal(self, mock_save):
        cs.flush_result('url', 'token', 'ctx', {'foo': 'bar'})
        mock_save.assert_called_once()

    @patch('checkpoint_service.paginate_document')
    @patch('checkpoint_service.save_results')
    def test_flush_result_body_too_large(self, mock_save, mock_pag):
        error = BodyTooLargeError(body_size=1024, max_body_size=512)
        mock_save.side_effect = [error, None, None]
        mock_pag.return_value = [{'part': 1}, {'part': 2}]
        cs.flush_result('url', 'token', 'ctx', {'foo': 'baz'})
        # Should try initial save + two page saves
        self.assertEqual(mock_save.call_count, 3)
        mock_pag.assert_called_once()

    @patch('checkpoint_service.save_results')
    def test_flush_checkpoint_normal(self, mock_save):
        cs.flush_checkpoint('url', 'token', 'id', 10, {'items': {'x': 1}})
        mock_save.assert_called_once()

    @patch('checkpoint_service.paginate_document')
    @patch('checkpoint_service.save_results')
    def test_flush_checkpoint_body_too_large(self, mock_save, mock_pag):
        error = BodyTooLargeError(body_size=2048, max_body_size=1024)
        mock_save.side_effect = [error, None, None]
        mock_pag.return_value = [{'page': 1}, {'page': 2}]
        cs.flush_checkpoint('url', 'token', 'id', 20, {'things': {'y': 2}})
        self.assertEqual(mock_save.call_count, 3)
        mock_pag.assert_called_once()

    @patch('checkpoint_service.get_latest_engine_results')
    def test_load_previous_and_load_result(self, mock_get):
        mock_get.return_value = {'data': 123}
        prev = cs.load_previous_results('u', 't', 'engine', 'ctx')
        self.assertEqual(prev, {'data': 123})
        result = cs.load_result('u', 't', 'engine', 'ctx')
        self.assertEqual(result, {'data': 123})
        mock_get.return_value = {}
        result_none = cs.load_result('u', 't', 'engine', 'ctx')
        self.assertIsNone(result_none)


    def test_flush_dirty_entries_no_storer_raises(self):
        # Should raise ValueError if no storer provided
        cache = cs.WriteBehindResultsCache(capacity=2, engine_name='example_engine_name')
        cache.put('mykey', {"some": "data"})
        with self.assertRaises(RuntimeError) as cm:
            cache.flush_dirty_entries()
        self.assertEqual(str(cm.exception), "No API URL or analytics token")


if __name__ == '__main__':
    unittest.main()
