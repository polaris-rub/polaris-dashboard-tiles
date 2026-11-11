import copy
import unittest
from collections import OrderedDict

from mock_write_behind_cache import MockWriteBehindCache

class TestMockWriteBehindCache(unittest.TestCase):
    def test_initial_states_none(self):
        cache = MockWriteBehindCache()
        # Internal store should be an OrderedDict and initially empty
        self.assertIsInstance(cache._store, OrderedDict)
        self.assertEqual(len(cache._store), 0)

    def test_initial_states_provided_deepcopy(self):
        original = {'a': {'x': 1}}
        cache = MockWriteBehindCache(initial_states=original)
        # Modifying the original should not affect cache._store
        original['a']['x'] = 2
        stored = cache._store['a']
        self.assertEqual(stored['x'], 1)

    def test_get_existing_key_returns_deepcopy(self):
        data = {'nested': {'value': 5}}
        cache = MockWriteBehindCache(initial_states={'key1': data})
        result = cache.get('key1')
        # Returned result should match
        self.assertEqual(result, data)
        # Modifying returned should not affect internal store
        result['nested']['value'] = 10
        self.assertEqual(cache._store['key1']['nested']['value'], 5)

    def test_get_nonexistent_key_default_none(self):
        cache = MockWriteBehindCache()
        result = cache.get('missing')
        # Default default is {}, deep-copied
        self.assertEqual(result, {})
        # Mutate result should not add to store
        result['foo'] = 'bar'
        self.assertNotIn('missing', cache._store)

    def test_get_nonexistent_key_with_default(self):
        cache = MockWriteBehindCache()
        default_val = {'d': 9}
        result = cache.get('miss', default=default_val)
        self.assertEqual(result, default_val)
        # Mutating default returned does not affect original default_val
        result['d'] = 10
        self.assertEqual(default_val['d'], 9)

    def test_put_and_get(self):
        cache = MockWriteBehindCache()
        data = {'z': 3}
        cache.put('new', data)
        # Internal store updated
        self.assertIn('new', cache._store)
        self.assertEqual(cache._store['new'], data)
        # get returns copy
        fetched = cache.get('new')
        self.assertEqual(fetched, data)
        fetched['z'] = 4
        self.assertEqual(cache._store['new']['z'], 3)

    def test_put_deepcopy(self):
        cache = MockWriteBehindCache()
        original = {'k': [1, 2, 3]}
        cache.put('list', original)
        # Modify original after put should not affect store
        original['k'].append(4)
        self.assertEqual(cache._store['list']['k'], [1, 2, 3])

    def test_order_preservation_with_initial_ordereddict(self):
        init = OrderedDict([('first', 1), ('second', 2), ('third', 3)])
        cache = MockWriteBehindCache(initial_states=init)
        # _store should preserve order
        self.assertIsInstance(cache._store, OrderedDict)
        self.assertEqual(list(cache._store.keys()), ['first', 'second', 'third'])

    def test_put_preserves_insertion_order(self):
        cache = MockWriteBehindCache()
        cache.put('one', 1)
        cache.put('two', 2)
        cache.put('three', 3)
        self.assertEqual(list(cache._store.keys()), ['one', 'two', 'three'])

if __name__ == '__main__':
    unittest.main()
