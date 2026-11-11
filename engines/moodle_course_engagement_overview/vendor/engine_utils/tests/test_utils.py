import time
import unittest
from unittest.mock import patch, Mock
import requests
from requests.exceptions import HTTPError

import utils
from utils import (
    BodyTooLargeError,
    get_statements_page,
    get_existing_results,
    get_latest_engine_results,
    save_results,
)

class TestBodyTooLargeError(unittest.TestCase):
    def test_error_attributes_and_message(self):
        err = BodyTooLargeError(body_size=1024, max_body_size=512)
        self.assertEqual(err.body_size, 1024)
        self.assertEqual(err.max_body_size, 512)
        msg = str(err)
        self.assertIn("1024 bytes", msg)
        self.assertIn("512 bytes", msg)

class TestGetStatementsPage(unittest.TestCase):
    def setUp(self):
        utils.PROCESSED_STATEMENTS = 0
        utils.last_fetching_time = time.time() - 5

    @patch('utils.session.post')
    def test_successful_fetch_and_payload(self, mock_post):
        fake_resp = Mock()
        fake_resp.raise_for_status = Mock()
        fake_resp.json.return_value = {'statements': [1, 2, 3]}
        mock_post.return_value = fake_resp

        result = get_statements_page(
            api_url='http://api',
            analytics_token='tok',
            last_object_id='OBJ123',
            retries=1,
            additional_filters={'foo': 'bar'}
        )

        mock_post.assert_called_once_with(
            'http://api/api/v1/provider/data',
            headers={'Authorization': 'Basic tok'},
            json={'page_size': utils.PAGE_SIZE, 'last_object_id': 'OBJ123', 'foo': 'bar'},
            timeout=100
        )
        self.assertEqual(result, [1, 2, 3])
        self.assertEqual(utils.PROCESSED_STATEMENTS, 3)

    @patch('utils.session.post', side_effect=requests.exceptions.Timeout())
    @patch('time.sleep', return_value=None)
    def test_retry_exhaustion_raises(self, mock_sleep, mock_post):
        with self.assertRaises(Exception) as cm:
            get_statements_page('u', 't', retries=2)
        self.assertIn("Max retries reached", str(cm.exception))
        self.assertEqual(mock_post.call_count, 3)

class TestGetExistingResults(unittest.TestCase):
    @patch('utils.session.post')
    def test_successful_call_and_payload(self, mock_post):
        fake_resp = Mock()
        fake_resp.raise_for_status = Mock()
        fake_resp.json.return_value = {'data': 42}
        mock_post.return_value = fake_resp

        data = get_existing_results(
            api_url='http://base',
            analytics_token='tok',
            engine_name='E',
            context_id='CTX',
            page_size=5,
            engine_filters={'x': 'y'}
        )
        mock_post.assert_called_once_with(
            'http://base/api/v1/provider/results',
            json={'context_id': 'CTX', 'page_size': 5, 'name': 'E', 'x': 'y'},
            headers={'Authorization': 'Basic tok'}
        )
        self.assertEqual(data, {'data': 42})

    @patch('utils.session.post')
    @patch('time.sleep', return_value=None)
    def test_retry_then_success(self, mock_sleep, mock_post):
        fake_resp = Mock()
        fake_resp.raise_for_status = Mock()
        fake_resp.json.return_value = {'ok': True}
        mock_post.side_effect = [requests.exceptions.RequestException(), fake_resp]

        data = get_existing_results('u', 't', retries=1)
        self.assertEqual(data, {'ok': True})
        self.assertEqual(mock_post.call_count, 2)

class TestGetLatestEngineResults(unittest.TestCase):
    @patch('utils.get_existing_results')
    def test_no_first_page_returns_none(self, mock_get):
        mock_get.return_value = {'results': {'ENG': []}}
        self.assertIsNone(get_latest_engine_results('u', 't', 'ENG', 'CTX'))

    @patch('utils.get_existing_results')
    def test_single_page_no_pagination(self, mock_get):
        page = {'context_id': 'CTX', 'result': {'val': [1, 2, 3]}}
        mock_get.return_value = {'results': {'ENG': [page]}}
        out = get_latest_engine_results('u', 't', 'ENG', 'CTX')
        self.assertEqual(out, {'val': [1, 2, 3]})

    @patch('utils.get_existing_results')
    def test_multi_page_combination(self, mock_get):
        page0 = {'context_id': 'CTX', 'result': {'foo': [1], 'has_more_foo_entries': True}}
        page1 = {'context_id': 'CTX_page_1', 'result': {'foo': [2]}}
        def side_effect(api_url, analytics_token, engine_name=None, context_id=None,
                        page_size=None, retries=None, engine_filters=None):
            if context_id == 'CTX':
                return {'results': {'ENG': [page0]}}
            elif context_id == 'CTX_page_1':
                return {'results': {'ENG': [page1]}}
            return {'results': {'ENG': []}}
        mock_get.side_effect = side_effect

        combined = get_latest_engine_results('u', 't', 'ENG', 'CTX')
        self.assertEqual(combined, {'foo': [1, 2]})

class TestSaveResults(unittest.TestCase):
    def test_body_too_large_error(self):
        large_str = 'x' * utils.MAX_BODY_SIZE
        with self.assertRaises(BodyTooLargeError) as cm:
            save_results('http://u', 'tok', {'a': large_str})
        err = cm.exception
        self.assertTrue(err.body_size >= utils.MAX_BODY_SIZE)
        self.assertEqual(err.max_body_size, utils.MAX_BODY_SIZE)

    @patch('utils.session.send')
    def test_successful_send(self, mock_send):
        fake_response = Mock(ok=True)
        mock_send.return_value = fake_response

        resp = save_results('http://u', 'tok', {'a': 1})
        self.assertIs(resp, fake_response)
        self.assertEqual(mock_send.call_count, 1)

    @patch('time.sleep', return_value=None)
    @patch('utils.session.send')
    def test_send_retry_success(self, mock_send, mock_sleep):
        # First call: HTTPError via raise_for_status
        resp_fail = Mock(ok=False)
        resp_fail.raise_for_status.side_effect = HTTPError("fail")
        # Second call: success
        resp_ok = Mock(ok=True)
        mock_send.side_effect = [resp_fail, resp_ok]

        resp = save_results('http://u', 'tok', {'a': 1}, retries=1)
        self.assertIs(resp, resp_ok)
        self.assertEqual(mock_send.call_count, 2)

    @patch('time.sleep', return_value=None)
    @patch('utils.session.send', side_effect=requests.exceptions.RequestException("err"))
    def test_retry_exhaustion(self, mock_send, mock_sleep):
        with self.assertRaises(Exception) as cm:
            save_results('http://u', 'tok', {'a': 1}, retries=1)
        self.assertIn("Max retries reached", str(cm.exception))
        # Initial attempt + 1 retry = 2 calls
        self.assertEqual(mock_send.call_count, 2)

if __name__ == '__main__':
    unittest.main()
