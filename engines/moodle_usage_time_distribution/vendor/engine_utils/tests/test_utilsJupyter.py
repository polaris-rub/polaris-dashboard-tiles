import os
import json
import glob
import math
import tempfile
import shutil
import unittest
from unittest.mock import patch, Mock
import inspect

import utils as u
import utilsJupyter as uj

class TestUtilsJupyter(unittest.TestCase):
    def setUp(self):
        # Create a temporary directory and switch to it for isolated file operations
        self.original_cwd = os.getcwd()
        self.test_dir = tempfile.mkdtemp()
        os.chdir(self.test_dir)

    def tearDown(self):
        # Return to original directory and clean up
        os.chdir(self.original_cwd)
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_read_broken_json(self):
        # Create a broken JSON file (multiple JSON objects without array brackets)
        content = '{"a": 1}\n{"b": 2}'
        path = os.path.join(self.test_dir, 'broken.json')
        with open(path, 'w') as f:
            f.write(content)
        result = uj.read_broken_json(path)
        self.assertIsInstance(result, list)
        self.assertEqual(result, [{"a": 1}, {"b": 2}])

    def test_get_statements_valid_json(self):
        # Create a valid JSON file
        data = [{"foo": "bar"}, {"baz": 123}]
        path = os.path.join(self.test_dir, 'sample.json')
        with open(path, 'w') as f:
            json.dump(data, f)
        statements = uj.get_statements(None, None, file_to_read=path)
        self.assertEqual(len(statements), 2)
        # Expect hardcoded 24-char zero-padded hex string IDs
        self.assertEqual(statements[0]['_id'], "000000000000000000000001")
        self.assertEqual(statements[1]['_id'], "000000000000000000000002")
        self.assertEqual(statements[0]['foo'], 'bar')
        self.assertEqual(statements[1]['baz'], 123)

    def test_get_statements_fallback_to_broken_json(self):
        # When JSON loading fails, fallback to read_broken_json
        content = '{"x": 9}\n{"y": 10}'
        path = os.path.join(self.test_dir, 'broken2.json')
        with open(path, 'w') as f:
            f.write(content)
        # Monkey-patch json.load to raise a ValueError initially
        original_json_load = json.load
        def fail_then_restore(fp):
            json.load = original_json_load
            raise ValueError("Invalid JSON")
        json.load = fail_then_restore
        try:
            statements = uj.get_statements(None, None, file_to_read=path)
        finally:
            json.load = original_json_load
        self.assertEqual(len(statements), 2)
        # Expect hardcoded 24-char zero-padded hex string IDs
        self.assertEqual(statements[0]['_id'], "000000000000000000000001")
        self.assertEqual(statements[1]['_id'], "000000000000000000000002")
        self.assertEqual(statements[0]['x'], 9)
        self.assertEqual(statements[1]['y'], 10)

    def test_get_statements_page(self):
        # Should return empty list when last_object_id is provided
        page_with_id = uj.get_statements_page(None, None, last_object_id='any')
        self.assertEqual(page_with_id, [])
        # Should delegate to get_statements when last_object_id is None
        with patch('utilsJupyter.get_statements', return_value=['a', 'b']) as mock_get:
            page_no_id = uj.get_statements_page(None, None, last_object_id=None)
            mock_get.assert_called_once_with(None, None)
            self.assertEqual(page_no_id, ['a', 'b'])
    def test_get_statements_page2(self):
        # Should return empty list when last_object_id is provided
        with patch('utilsJupyter.get_statements', return_value=[]):
            page_with_id = uj.get_statements_page(None, None, last_object_id='any')
            self.assertEqual(page_with_id, [])

        # Should delegate to get_statements when last_object_id is None
        with patch('utilsJupyter.get_statements', return_value=['a', 'b']) as mock_get:
            page_no_id = uj.get_statements_page(None, None, last_object_id=None)
            mock_get.assert_called_once_with(None, None)
            self.assertEqual(page_no_id, ['a', 'b'])

        # Should return only statements with _id strictly greater than last_object_id
        data = [
            {"_id": "000000000000000000000001", "v": 1},
            {"_id": "000000000000000000000002", "v": 2},
            {"_id": "000000000000000000000003", "v": 3},
        ]
        with patch('utilsJupyter.get_statements', return_value=data):
            page_after_1 = uj.get_statements_page(None, None, last_object_id="000000000000000000000001")
            self.assertEqual([s["v"] for s in page_after_1], [2, 3])

            page_after_3 = uj.get_statements_page(None, None, last_object_id="000000000000000000000003")
            self.assertEqual(page_after_3, [])


    def test_get_existing_results_empty(self):
        # No results directory: expect zero results
        res = uj.get_existing_results(None, None, engine_name='engine_empty')
        self.assertEqual(res['total_results'], 0)
        self.assertIn('engine_empty', res['results'])
        self.assertEqual(res['results']['engine_empty'], [])

    def test_get_existing_results_with_context_id(self):
        engine = 'engine_ctx'
        ctx = 'ctx123'
        data = {'x': 42}
        os.makedirs(f'results/{engine}', exist_ok=True)
        filepath = f'results/{engine}/result_{ctx}.json'
        with open(filepath, 'w') as f:
            json.dump(data, f)
        res = uj.get_existing_results(None, None, engine_name=engine, context_id=ctx)
        self.assertEqual(res['total_results'], 1)
        self.assertEqual(res['context_id'], ctx)
        self.assertEqual(res['results'][engine][0], data)

    def test_get_existing_results_with_filters_equality(self):
        engine = 'engine_filt'
        os.makedirs(f'results/{engine}', exist_ok=True)
        match = {'meta': {'a': 1}}
        non_match = {'meta': {'a': 2}}
        with open(f'results/{engine}/result_m1.json', 'w') as f:
            json.dump(match, f)
        with open(f'results/{engine}/result_m2.json', 'w') as f:
            json.dump(non_match, f)
        # Filter for meta.a == 1
        res = uj.get_existing_results(None, None, engine_name=engine,
                                      engine_filters={'meta.a': 1})
        self.assertEqual(res['total_results'], 1)
        results_list = res['results'][engine]
        self.assertEqual(results_list[0]['meta']['a'], 1)

    def test_get_existing_results_filters_in_operator(self):
        engine = 'engine_in'
        os.makedirs(f'results/{engine}', exist_ok=True)
        data1 = {'meta': {'a': 1}}
        data2 = {'meta': {'a': 2}}
        with open(f'results/{engine}/result_i1.json', 'w') as f:
            json.dump(data1, f)
        with open(f'results/{engine}/result_i2.json', 'w') as f:
            json.dump(data2, f)
        # Filter with $in operator
        res = uj.get_existing_results(None, None, engine_name=engine,
                                      engine_filters={'meta.a': {'$in': [2]}})
        self.assertEqual(res['total_results'], 1)
        self.assertEqual(res['results'][engine][0]['meta']['a'], 2)

    def test_get_existing_results_filters_missing_field(self):
        engine = 'engine_missing'
        os.makedirs(f'results/{engine}', exist_ok=True)
        valid = {'meta': {'a': 1}}
        valid2 = {'other': {'b': 2}}
        with open(f'results/{engine}/result_1.json', 'w') as f:
            json.dump(valid, f)
        with open(f'results/{engine}/result_2.json', 'w') as f:
            json.dump(valid2, f)
        # Filter for missing nested field should exclude second
        res = uj.get_existing_results(None, None, engine_name=engine,
                                      engine_filters={'meta.a': 1})
        self.assertEqual(res['total_results'], 1)
        self.assertEqual(res['results'][engine][0]['meta']['a'], 1)

    def test_get_existing_results_broken_json_fallback(self):
        engine = 'engine_broken'
        os.makedirs(f'results/{engine}', exist_ok=True)
        filepath = f'results/{engine}/result_test.json'
        # Write broken JSON
        with open(filepath, 'w') as f:
            f.write('{"a": 1}\n{"b": 2}')
        # Patch read_broken_json fallback
        with patch('utilsJupyter.read_broken_json', return_value=[{'a': 1}, {'b': 2}]) as mock_rb:
            res = uj.get_existing_results(None, None, engine_name=engine)
            mock_rb.assert_called()
        self.assertEqual(res['total_results'], 1)
        self.assertEqual(res['results'][engine][0], [{'a': 1}, {'b': 2}])

    def test_get_existing_results_page_size_single_engine(self):
        engine = 'engine_page'
        os.makedirs(f'results/{engine}', exist_ok=True)
        # Create multiple result files
        for i in range(5):
            with open(f'results/{engine}/result_{i}.json', 'w') as f:
                json.dump({'i': i}, f)
        res = uj.get_existing_results(None, None, engine_name=engine, page_size=2)
        self.assertEqual(res['total_results'], 5)
        self.assertEqual(res['page_size'], 2)
        self.assertEqual(res['total_pages'], math.ceil(5/2))
        self.assertEqual(len(res['results'][engine]), 2)

    def test_save_results_and_load(self):
        token = 'tok_save'
        os.makedirs(f'results/{token}', exist_ok=True)
        uj.outfile_counter = 0
        sample = {'context_id': 'cid', 'time': 99, 'data': 'value'}
        uj.save_results(None, token, sample)
        files = glob.glob(f'results/{token}/result_*.json')
        self.assertEqual(len(files), 1)
        with open(files[0], 'r') as f:
            saved = json.load(f)
        self.assertEqual(saved['time'], 0)
        self.assertEqual(saved['context_id'], 'cid')
        self.assertEqual(saved['data'], 'value')

    def test_function_signatures_match(self):
        utils_funcs = {name for name, obj in inspect.getmembers(u, inspect.isfunction)}
        uj_funcs = {name for name, obj in inspect.getmembers(uj, inspect.isfunction)}
        common = utils_funcs & uj_funcs
        expected = {'get_statements_page', 'get_existing_results', 'save_results'}
        self.assertTrue(expected.issubset(common), f"Expected common functions {expected}, found {common}")
        # Compare signatures
        for name in expected:
            sig_u = inspect.signature(getattr(u, name))
            sig_uj = inspect.signature(getattr(uj, name))
            self.assertEqual(sig_u, sig_uj, f"Signature mismatch for {name}: {sig_u} != {sig_uj}")

    def test_get_existing_results_no_filters_returns_all(self):
        engine = 'engine_all_2'
        os.makedirs(f'results/{engine}', exist_ok=True)
        items = [{'n': i} for i in range(3)]
        for idx, item in enumerate(items):
            with open(f'results/{engine}/result_{idx}.json', 'w') as f:
                json.dump(item, f)
        res = uj.get_existing_results(None, None, engine_name=engine)
        # Default behavior should return all items without filters
        self.assertEqual(res['total_results'], 3)
        self.assertEqual(res.get('page_size'), 3)
        self.assertEqual(res.get('total_pages'), 1)
        self.assertEqual(len(res['results'][engine]), 3)

    def test_get_existing_results_default_paging_limits_to_page_size(self):
        engine = 'engine_limit'
        os.makedirs(f'results/{engine}', exist_ok=True)
        # Create more files than default page_size (10)
        for i in range(12):
            with open(f'results/{engine}/result_{i}.json', 'w') as f:
                json.dump({f"i": i}, f)
        res = uj.get_existing_results(None, None, engine_name=engine, page_size=10)
        # Should limit returned items to default page_size
        self.assertEqual(res['total_results'], 12)
        self.assertEqual(res['page_size'], 10)
        self.assertEqual(res['total_pages'], 2)
        self.assertEqual(len(res['results'][engine]), 10)

    def test_get_existing_results_multiple_filters(self):
        engine = 'engine_multi'
        os.makedirs(f'results/{engine}', exist_ok=True)
        # Create files with varying nested meta fields
        data1 = {'meta': {'a': 1, 'b': 2}}
        data2 = {'meta': {'a': 1, 'b': 3}}
        data3 = {'meta': {'a': 2, 'b': 2}}
        for idx, item in enumerate([data1, data2, data3]):
            with open(f'results/{engine}/result_{idx}.json', 'w') as f:
                json.dump(item, f)
        # Filter for meta.a == 1 AND meta.b == 2
        filters = {'meta.a': 1, 'meta.b': 2}
        res = uj.get_existing_results(None, None, engine_name=engine,
                                      engine_filters=filters)
        # Only data1 should match
        self.assertEqual(res['total_results'], 1)
        result_item = res['results'][engine][0]
        self.assertEqual(result_item['meta']['a'], 1)
        self.assertEqual(result_item['meta']['b'], 2)

if __name__ == '__main__':
    unittest.main()
