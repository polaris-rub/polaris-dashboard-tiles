import unittest
from unittest.mock import patch, Mock

from pagination_utils import get_json_serialized_size, paginate_document, document_fits_limit, combine_pages, \
    candidate_doc_with_chunk, create_chunk_from_remaining, MAX_BODY_SIZE
from utils import save_results, BodyTooLargeError


class TestDocumentFunctions(unittest.TestCase):
    def setUp(self):
        # A sample document with raw_scores containing 10 entries.
        self.doc = {
            "time": 123456789,
            "context_id": "blueprint_42",
            "result": {
                "raw_scores": {
                    f"attempt_{i}": {
                        "scaled": i * 0.1,
                        "raw": i,
                        "min": 0.0,
                        "max": 10.0,
                        "item_id": f"item_{i}",
                        "type": "score",
                        "timestamp": "2023-03-15T12:00:00Z"
                    } for i in range(1, 11)  # 10 entries
                },
                "blueprint_properties": {
                    "type": "exam",
                    "semester": "SS2023",
                    "timestamp": "2023-03-15T12:00:00Z"
                }
            }
        }



    def test_get_json_serialized_size(self):
        size = get_json_serialized_size(self.doc)
        self.assertIsInstance(size, int)
        self.assertGreater(size, 0)

    def test_document_fits_limit(self):
        # With a generous limit, the document should fit.
        self.assertTrue(document_fits_limit(self.doc, max_size=10 ** 7))
        # Create a huge document that should not fit.
        huge_doc = {
            "time": 123456789,
            "context_id": "blueprint_huge",
            "result": {
                "raw_scores": {
                    f"attempt_{i}": {
                        "scaled": i,
                        "raw": i,
                        "min": 0,
                        "max": i,
                        "item_id": f"item_{i}",
                        "type": "score",
                        "timestamp": "2023-03-15T12:00:00Z"
                    } for i in range(100000)
                },
                "blueprint_properties": {
                    "type": "exam",
                    "semester": "SS2023",
                    "timestamp": "2023-03-15T12:00:00Z"
                }
            }
        }
        self.assertFalse(document_fits_limit(huge_doc, max_size=10 ** 7))

    def test_paginate_document_raw_scores(self):
        # In self.doc, raw_scores is larger with 10 entries; chunk_size 5 should yield 2 pages.

        pages = paginate_document(self.doc, max_size=1000, max_size_security_distance=0)
        self.assertEqual(len(pages), 3)
        # Check first page:
        self.assertNotIn("page", pages[0]["context_id"])
        for i in range(len(pages) - 1):
            self.assertNotIn("page_i", pages[0]["context_id"])
            self.assertTrue(pages[i]["result"].get("has_more_raw_scores_entries"))
        self.assertFalse(pages[-1]["result"].get("has_more_raw_scores_entries"))
        # Second page: should have entries, modified context_id, and no flag.

        combined = combine_pages(pages)
        self.assertDictEqual(combined, self.doc)

    def test_paginate_document_blueprint_properties(self):
        # Create a document where blueprint_properties is larger.
        doc = {
            "time": 123456789,
            "context_id": "blueprint_42",
            "result": {
                "raw_scores": {},
                "blueprint_properties": {f"prop_{i}": f"value_{i}" for i in range(100)}
            }
        }
        pages = paginate_document(doc, max_size=1000, max_size_security_distance=0)
        self.assertEqual(len(pages), 4)
        # self.assertEqual(len(pages[0]["result"]["blueprint_properties"]), 4)
        # self.assertEqual(len(pages[1]["result"]["blueprint_properties"]), 4)
        # self.assertEqual(len(pages[2]["result"]["blueprint_properties"]), 2)

        # Check that the has_more flag is set for all but the last page.
        self.assertTrue(pages[0]["result"].get("has_more_blueprint_properties_entries", False))
        self.assertTrue(pages[1]["result"].get("has_more_blueprint_properties_entries", False))
        self.assertTrue(pages[2]["result"].get("has_more_blueprint_properties_entries", False))
        self.assertFalse("has_more_blueprint_properties_entries" in pages[3]["result"])
        blueprint_properties = {k: v for page in pages for k, v in page['result']['blueprint_properties'].items()}
        for i in range(100):
            self.assertEqual(blueprint_properties[f"prop_{i}"], f"value_{i}")


class TestDocumentFunctions_2(unittest.TestCase):
    def setUp(self):
        self.doc = {
            "time": 123456789,
            "context_id": "blueprint_42",
            "result": {
                "raw_scores": {
                    f"euiaeuiaeattempt_{i}//eaiuaieitem_{j}/0": {"scaled": j * 0.1, "raw": j, "min": 0.0, "max": 10.0, "item_id": f"item_{j}",
                                     "type": "score", "timestamp": "2023-03-15T12:00:00Z"} for j in range(1,20) for i in range(1, 20000)
                },
                "blueprint_properties": {
                    "type": "supervised exam",
                    "semester": None,
                    "semester_time_based": "WiSe 2022",
                    "timestamp": "2022-11-22T17:18:19.68896+01:00"
                }
            }
        }

    @patch('utils.session.send')
    def test_combine_pages_with_end_to_end_test(self, mock_send):
        # Mock a successful HTTP response so save_results doesn’t actually POST anywhere
        mock_send.return_value = Mock(ok=True)

        # Paginate using the real utility
        pages = paginate_document(doc=self.doc, max_size=MAX_BODY_SIZE)

        # Each page must serialize under the size limit, and save_results must not raise
        for idx, page in enumerate(pages):
            with self.subTest(page=idx):
                size = get_json_serialized_size(page)
                self.assertLess(
                    size,
                    MAX_BODY_SIZE,
                    f"Page {idx} unexpected size {size} ≥ MAX_BODY_SIZE ({MAX_BODY_SIZE})"
                )
                try:
                    save_results("http://uiae.de", "uaie", page)
                except BodyTooLargeError as e:
                    self.fail(f"BodyTooLargeError for page {idx}: {e}")
    def test_get_json_serialized_size(self):
        size = get_json_serialized_size(self.doc)
        self.assertIsInstance(size, int)
        self.assertGreater(size, 0)

    def test_get_json_serialized_size(self):

        size = get_json_serialized_size({'a': 1, 'b': 2})
        self.assertEqual(size, 19)
        size = get_json_serialized_size({'a': "uiae1", 'b': 2})
        self.assertEqual(size, 25)

    def test_get_json_serialized_size_2(self):

        size = get_json_serialized_size({'blueprint_properties': {'semester': None, 'semester_time_based': 'WiSe 2022', 'timestamp': '2022-11-22T17:18:19.68896+01:00', 'type': 'supervised exam'}, 'raw_scores': []})
        self.assertEqual(size, 167)

    def test_document_fits_limit(self):
        huge_doc = {"result": {"x": "y" * 1000000}}
        self.assertTrue(document_fits_limit(huge_doc, max_size=10 ** 7))
        self.assertFalse(document_fits_limit(huge_doc, max_size=10))


class TestDynamicPagination_2(unittest.TestCase):
    def setUp(self):
        self.doc = {"result": {"items": {f"{k}": k for k in range(1000)}}, "context_id": "blueprint_12343"}
        empty = []
        overhead = get_json_serialized_size(candidate_doc_with_chunk(self.doc, 'items', empty))
        container_size = get_json_serialized_size(self.doc['result'])
        self.max_size = overhead + (container_size / 2 + 1) + len('{"has_more_items_entries":true}')

    def test_paginate_document_list(self):
        pages = paginate_document(self.doc, max_size=self.max_size, max_size_security_distance=0)

        self.assertGreater(len(pages), 1)
        self.assertTrue(pages[0]['result'].get('has_more_items_entries', False))
        self.assertGreater(len(pages[1]['result']['items']), 0)
        self.assertFalse('has_more_items_entries' in pages[len(pages) - 1]['result'])
        for i in range(len(pages)):
            if i > 0:
                self.assertIn(f'blueprint_12343_page_{i}', pages[i].get('context_id', ''))
            else:
                self.assertNotIn(f'blueprint_12343_page_{i}', pages[i].get('context_id', ''))
        combined = combine_pages(pages)
        self.assertEqual(combined, self.doc)

    def test_combine_pages(self):
        pages = paginate_document(self.doc, max_size=self.max_size, max_size_security_distance=0)
        combined = combine_pages(pages)
        self.assertEqual(combined['result'], self.doc['result'])


class TestHelperFunctions(unittest.TestCase):
    def test_create_chunk_from_remaining_dict(self):
        original = {'a': 1, 'b': 2, 'c': 3}
        chunk = create_chunk_from_remaining(['b', 'a', 'c'], 2, dict, original)
        self.assertEqual(chunk, {'b': 2, 'a': 1})

    def test_create_chunk_from_remaining_list(self):
        self.assertEqual(create_chunk_from_remaining([1, 2, 3, 4], 2, list, None), [1, 2])

    def test_create_chunk_from_remaining_set(self):
        # combine_pages must raise for unsupported set type
        with self.assertRaises(ValueError) as cm:
            chunk = create_chunk_from_remaining([3, 1, 2], 2, set, None)
        self.assertIn("Unsupported container type", str(cm.exception))

    def test_candidate_doc_with_chunk(self):
        doc = {'result': {'field': [1, 2, 3]}, 'context_id': 'ctx'}
        new_chunk = [1]
        new_doc = candidate_doc_with_chunk(doc, 'field', new_chunk)
        self.assertNotEqual(doc['result']['field'], new_doc['result']['field'])
        self.assertEqual(new_doc['result']['field'], new_chunk)


class TestNoContainer(unittest.TestCase):
    def test_no_container(self):
        doc = {'result': {'value': 123}}
        pages = paginate_document(doc, max_size=100, max_size_security_distance=0)
        self.assertEqual(pages, [doc])
        self.assertEqual(combine_pages(pages), doc)


class TestUnsplittableError(unittest.TestCase):
    def test_unsplittable(self):
        doc = {'result': {'field': 'x' * 100}}
        empty = ''
        overhead = get_json_serialized_size(candidate_doc_with_chunk(doc, 'field', empty))
        pages = paginate_document(doc, max_size=overhead, max_size_security_distance=0)
        self.assertEqual(len(pages), 1)
        self.assertEqual(doc, pages[0])


class TestCombineListAndSet(unittest.TestCase):
    def test_combine_pages_list(self):
        # Document with a list container
        doc = {"context_id": "list_ctx", "result": {"nums": list(range(100))}}
        # Compute overhead so that paginate_document actually splits
        empty = []
        overhead = get_json_serialized_size(candidate_doc_with_chunk(doc, 'nums', empty))
        container_size = get_json_serialized_size(doc['result'])
        # Allow roughly half of the container per page, plus flag size
        max_size = overhead + (container_size / 2 + 1) + len('{"has_more_nums_entries":true}')
        pages = paginate_document(doc, max_size=max_size, max_size_security_distance=0)

        # Pagination should have occurred
        self.assertGreater(len(pages), 1)
        self.assertTrue(pages[0]['result'].get('has_more_nums_entries', False))
        # Subsequent pages should have a modified context_id
        for i in range(1, len(pages)):
            self.assertIn(f'list_ctx_page_{i}', pages[i].get('context_id', ''))

        # Recombine and verify identity
        combined = combine_pages(pages)
        self.assertEqual(combined, doc)

    def test_combine_pages_set(self):
        # Document with a set container
        values = set(range(10000))
        doc = {"context_id": "set_ctx", "result": {"vals": values}}

        # paginate_document should see no splittable container and return it as-is
        pages = paginate_document(doc, max_size=1000, max_size_security_distance=0)
        self.assertEqual(pages, [doc])

        combine_pages(pages)

    def test_combine_pages_none(self):
        # Document with a set container

        # paginate_document should see no splittable container and return it as-is
        pages = combine_pages(None)
        self.assertEqual(pages, None)

if __name__ == "__main__":
    unittest.main()
