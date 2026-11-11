import time
import unittest
from unittest.mock import patch, MagicMock

import iterative_statement_streaming as iss


class TestStreamStatements(unittest.TestCase):
    def setUp(self):
        # Reset global state
        iss.processed_statement_count = 0
        iss.last_object_id_global = None

    @patch('iterative_statement_streaming.get_statements_page')
    @patch('iterative_statement_streaming.load_checkpoint')
    @patch('iterative_statement_streaming.flush_checkpoint')
    @patch('iterative_statement_streaming.WriteBehindResultsCache')
    def test_no_statements_calls_flush(self, mock_cache_cls, mock_flush_checkpoint, mock_load_checkpoint,
                                       mock_get_page):
        # Mock checkpoint load to return no previous state
        mock_load_checkpoint.return_value = (None, 0, {})
        # First call returns empty list
        mock_get_page.return_value = []
        # Cache mock
        mock_cache = MagicMock()
        mock_cache_cls.return_value = mock_cache
        # Dummy process_statement (should not be invoked)
        proc = MagicMock()
        # Run with fresh_start True
        iss.stream_statements('token', 'url', fresh_start=True, types_of_objects=['type'], engine_name='eng',
                              process_statement=proc)
        # Only one fetch attempt
        mock_get_page.assert_called_once()
        # Processing callback not called
        proc.assert_not_called()
        # Flush dirty entries and final checkpoint flush
        mock_cache.flush_dirty_entries.assert_called_once()
        mock_flush_checkpoint.assert_called_once()

    @patch('iterative_statement_streaming.get_statements_page')
    @patch('iterative_statement_streaming.load_checkpoint')
    @patch('iterative_statement_streaming.flush_checkpoint')
    @patch('iterative_statement_streaming.WriteBehindResultsCache')
    @patch('iterative_statement_streaming.ThreadPoolExecutor')
    def test_process_multiple_pages(self, mock_executor_cls, mock_cache_cls, mock_flush_checkpoint,
                                    mock_load_checkpoint, mock_get_page):
        # Setup checkpoint load
        mock_load_checkpoint.return_value = (None, 0, {})
        # Page 1 has two statements, page 2 empty
        stmt1 = {'_id': 'id1', 'object': {'definition': {'type': 'X'}}}
        stmt2 = {'_id': 'id2', 'object': {'definition': {'type': 'X'}}}
        mock_get_page.side_effect = [[stmt1, stmt2], []]
        # Mock cache
        mock_cache = MagicMock()
        mock_cache_cls.return_value = mock_cache
        # Executor returns future pointing to next page
        mock_executor = MagicMock()
        future = MagicMock()
        future.result.return_value = []
        mock_executor.submit.return_value = future
        mock_executor_cls.return_value = mock_executor
        # Mock process_statement to return list of object IDs
        proc = MagicMock(return_value={'X': ['objA', 'objB']})
        # Run
        iss.stream_statements('token', 'url', fresh_start=False, types_of_objects=['obj'], engine_name='eng',
                              process_statement=proc)
        # Initial fetch only
        self.assertEqual(mock_get_page.call_count, 1)
        # Executor should have been used to prefetch next page
        mock_executor.submit.assert_called_once()
        args, _ = mock_executor.submit.call_args
        # First arg is the get_statements_page function
        self.assertEqual(args[0], iss.get_statements_page)
        # process_statement called for each stmt
        proc.assert_any_call(mock_cache, stmt1)
        proc.assert_any_call(mock_cache, stmt2)
        proc.assert_any_call(mock_cache, stmt1)
        proc.assert_any_call(mock_cache, stmt2)
        # After processing, final flushes called once
        mock_cache.flush_dirty_entries.assert_called_once()
        mock_flush_checkpoint.assert_called_once()

    @patch('iterative_statement_streaming.get_statements_page')
    @patch('iterative_statement_streaming.load_checkpoint')
    @patch('iterative_statement_streaming.flush_checkpoint')
    @patch('iterative_statement_streaming.WriteBehindResultsCache')
    @patch('iterative_statement_streaming.ThreadPoolExecutor')
    def test_periodic_flush_on_threshold(self, mock_executor_cls, mock_cache_cls, mock_flush_checkpoint,
                                         mock_load_checkpoint, mock_get_page):
        # Setup checkpoint load
        mock_load_checkpoint.return_value = (None, 0, {})
        # Page returns six statements (3 ids × 2 types) then empty
        stmts = [
            {'_id': i, 'object': {'definition': {'type': t}}}
            for i in range(3) for t in ['type1', 'type2']
        ]
        mock_get_page.side_effect = [stmts, []]
        # Mock cache
        mock_cache = MagicMock()
        mock_cache_cls.return_value = mock_cache
        # Executor stub to fetch next page
        mock_executor = MagicMock()
        future = MagicMock()
        future.result.return_value = []
        mock_executor.submit.return_value = future
        mock_executor_cls.return_value = mock_executor
        # Mock process_statement returns a single object ID
        proc = MagicMock(return_value={'type1': ['obj1']})
        # Run with checkpoint_threshold=2 to trigger periodic flush after every 2 statements processed
        iss.stream_statements(
            'token',
            api_url='url',
            fresh_start=False,
            types_of_objects=['type1', 'type2'],
            engine_name='eng',
            process_statement=proc,
            checkpoint_threshold=2
        )
        # Expect cache.flush_dirty_entries twice: one at threshold, one at end
        self.assertEqual(mock_cache.flush_dirty_entries.call_count, 2)
        # Expect flush_checkpoint called twice as well
        self.assertEqual(mock_flush_checkpoint.call_count, 2)
        # Verify that processed_objects passed to flush_checkpoint includes all object IDs returned

    @patch('iterative_statement_streaming.get_statements_page')
    @patch('iterative_statement_streaming.load_checkpoint')
    @patch('iterative_statement_streaming.flush_checkpoint')
    @patch('iterative_statement_streaming.WriteBehindResultsCache')
    @patch('iterative_statement_streaming.ThreadPoolExecutor')
    def test_flush(self, mock_executor_cls, mock_cache_cls, mock_flush_checkpoint,
                   mock_load_checkpoint, mock_get_page):
        # Setup checkpoint load
        mock_load_checkpoint.return_value = (None, 0, {})
        # Page returns six statements (3 ids × 2 types) then empty
        stmts = [
            {'_id': f"{t}_{i}", 'object': {'definition': {'type': t}, 'id': f"obj_id{t}_{i}"}}
            for i in range(3) for t in ['type1', 'type2']
        ]
        stmts = sorted(stmts, key=lambda i: i['_id'])
        mock_get_page.side_effect = [stmts, []]
        # Mock cache
        mock_cache = MagicMock()
        mock_cache_cls.return_value = mock_cache
        # Executor stub to fetch next page
        mock_executor = MagicMock()
        future = MagicMock()
        future.result.return_value = []
        mock_executor.submit.return_value = future
        mock_executor_cls.return_value = mock_executor
        # Mock process_statement returns a single object ID
        proc = lambda cache, statement: {statement['object']['definition']['type']: [statement['object']['id']]}
        # Run with checkpoint_threshold=2 to trigger periodic flush after every 2 statements processed
        iss.stream_statements(
            'token',
            api_url='url',
            fresh_start=False,
            types_of_objects=['type1', 'type2'],
            engine_name='eng',
            process_statement=proc,
        )

        # Expect cache.flush_dirty_entries twice: one at threshold, one at end
        self.assertEqual(mock_cache.flush_dirty_entries.call_count, 1)
        # Expect flush_checkpoint called twice as well
        self.assertEqual(mock_flush_checkpoint.call_count, 1)
        # Verify that processed_objects passed to flush_checkpoint includes all object IDs returned
        types = ['type1', 'type2']
        result = {
            t: {
                f'obj_id{t}_{i}': {'last_object_id': f'{t}_{i}'}
                for i in range(3)
            }
            for t in types
        }
        self.assert_checkpoint_result(mock_flush_checkpoint, result, types)

        mock_get_page.side_effect = [stmts, []]
        proc = lambda cache, statement: {statement['object']['definition']['type']: []}

        mock_flush_checkpoint.reset_mock()
        # check whether
        iss.stream_statements(
            'token',
            api_url='url',
            fresh_start=False,
            types_of_objects=types,
            engine_name='eng',
            process_statement=proc,
        )

        self.assertEqual(mock_flush_checkpoint.call_count, 1)

        self.assert_checkpoint_result(mock_flush_checkpoint, result, types)

        mock_flush_checkpoint.reset_mock()

        mock_get_page.side_effect = [stmts, []]
        proc = lambda cache, statement: {statement['object']['definition']['type']: None}

        # check whether
        iss.stream_statements(
            'token',
            api_url='url',
            fresh_start=False,
            types_of_objects=types,
            engine_name='eng',
            process_statement=proc,
        )

        self.assertEqual(mock_flush_checkpoint.call_count, 1)
        self.assert_checkpoint_result(mock_flush_checkpoint, result, types)

        mock_flush_checkpoint.reset_mock()

        mock_get_page.side_effect = [stmts, []]
        proc = lambda cache, statement: None

        # check whether
        iss.stream_statements(
            'token',
            api_url='url',
            fresh_start=False,
            types_of_objects=types,
            engine_name='eng',
            process_statement=proc,
        )
        self.assertEqual(mock_flush_checkpoint.call_count, 1)
        self.assert_checkpoint_result(mock_flush_checkpoint, result, types)

    def assert_checkpoint_result(self, mock_flush_checkpoint, result, types):
        for call in mock_flush_checkpoint.call_args_list:
            args, _ = call
            processed_objects_arg = args[4]
            self.assertIsInstance(processed_objects_arg, dict)
            # Since proc always returns ['obj'], we expect 'obj' key present
            for t in types:
                self.assertIn(t, processed_objects_arg)
            self.assertEqual(processed_objects_arg, result)

    @patch('iterative_statement_streaming.get_statements_page')
    @patch('iterative_statement_streaming.load_checkpoint')
    @patch('iterative_statement_streaming.flush_checkpoint')
    @patch('iterative_statement_streaming.WriteBehindResultsCache')
    @patch('iterative_statement_streaming.ThreadPoolExecutor')
    def test_invalid_statement_processing_order(self, mock_executor_cls, mock_cache_cls, mock_flush_checkpoint,
                                                mock_load_checkpoint, mock_get_page):
        # Setup checkpoint load
        result = {
            'type1': {
                f'obj_id_2': {'last_object_id': "6"}
            },
            'type2': {}

        }
        mock_load_checkpoint.return_value = ("6", 6, result)
        # Page returns six statements (3 ids × 2 types) then empty
        mock_get_page.side_effect = [[{'_id': f"1", 'object': {'definition': {'type': 'type1'}, 'id': f"obj_id_2"}}], []]
        # Mock cache
        mock_cache = MagicMock()
        mock_cache_cls.return_value = mock_cache
        # Executor stub to fetch next page
        mock_executor = MagicMock()
        future = MagicMock()
        future.result.return_value = []
        mock_executor.submit.return_value = future
        mock_executor_cls.return_value = mock_executor
        # Mock process_statement returns a single object ID
        proc = lambda cache, statement: {statement['object']['definition']['type']: [statement['object']['id']]}
        # Run with checkpoint_threshold=2 to trigger periodic flush after every 2 statements processed
        with self.assertRaises(Exception) as cm:
            iss.stream_statements(
                'token',
                api_url='url',
                fresh_start=False,
                types_of_objects=['type1', 'type2'],
                engine_name='eng',
                process_statement=proc,
            )
            self.assertIn("Trying to process statements in wrong order id", str(cm.exception))
            self.assertIn("1", str(cm.exception))
            self.assertIn("6", str(cm.exception))




# def test_processed_objects_of_multiple_type(self):
