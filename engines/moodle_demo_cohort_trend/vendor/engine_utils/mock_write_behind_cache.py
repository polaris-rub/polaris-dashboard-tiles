import copy
from collections import OrderedDict
from unittest.mock import MagicMock


class MockWriteBehindCache(MagicMock):
    """
    A mock implementation of a write-behind cache, mainly for testing purposes.

    This class mimics the behavior of a key-value store with customizable initial states.
    It supports mocked `get` and `put` methods that simulate retrieval and storage
    of data with deep copying to ensure data isolation in tests.
    """
    def __init__(self, initial_states=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._store = OrderedDict() if initial_states is None else copy.deepcopy(initial_states)

        # Side effects definieren, ohne auf self.get() oder self.put() zuzugreifen
        def get_side_effect(key, default=None):
            return copy.deepcopy(self._store.get(key, default if default is not None else {}))

        def put_side_effect(key, value):
            self._store[key] = copy.deepcopy(value)

        # Side effects setzen
        object.__setattr__(self, 'get', MagicMock(side_effect=get_side_effect))
        object.__setattr__(self, 'put', MagicMock(side_effect=put_side_effect))