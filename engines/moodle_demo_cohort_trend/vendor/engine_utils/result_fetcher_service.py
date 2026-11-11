import time
from collections import OrderedDict

from checkpoint_service import load_result


class ResultFetcherCache:
    """
    A simple Least Recently Used (LRU) cache using an OrderedDict.

    Supports lazy loading of values via a loader function provided at initialization.
    When a requested key is missing, it is loaded on demand and cached.
    If adding a new key causes the cache to exceed its capacity, the least recently used
    entry is evicted.

    Methods:
        get(key, default=None): Retrieve the value for a key, loading it if necessary.
        items(): Return a view of current cache items (key, value pairs).
        to_dict(): Return a dictionary of cached items.
        clear(): Clear all entries from the cache.
    """

    def __init__(self, capacity: int, loader=None):
        self.capacity = capacity
        self.__cache = OrderedDict()
        self.loader = loader  # Function(key) -> value
        # self._lock = threading.Lock()
        self.request_count = 0
        self.cache_count = 0

    def get(self, key, default=None):
        if key in self.__cache:
            self.__cache.move_to_end(key)
            self.cache_count += 1
            return self.__cache[key]
        elif self.loader:
            start = time.time()
            value = self.loader(key)
            end = time.time()
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Loading key {key} took {end - start:.4f} seconds")
            self.request_count += 1
            if value is not None:
                self.__cache[key] = value
                if len(self.__cache) > self.capacity:
                    self._evict()
                return value
        return default

    def _evict(self):

        evicted_key, evicted_val = self.__cache.popitem(last=False)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Cache size exceeded, evicting  key {evicted_key}")

    def items(self):
        return self.__cache.items()

    def to_dict(self):
        return dict(self.__cache)

    def clear(self):
        self.__cache.clear()


class ResultFetcher(ResultFetcherCache):
    """
     A specialized ResultFetcherCache that fetches results from a remote analytics service.

     Uses the API URL, analytics token, and engine name provided at initialization to
     lazily load results based on a context ID.
     """
    def load_fun(self, context_id: str):
        return load_result(self.api_url, self.analytics_token, self.engine_name, context_id)

    def __init__(self, api_url, analytics_token: str, engine_name, capacity: int=500):
        super().__init__(capacity, self.load_fun)
        self.engine_name = engine_name
        self.api_url = api_url
        self.analytics_token = analytics_token
