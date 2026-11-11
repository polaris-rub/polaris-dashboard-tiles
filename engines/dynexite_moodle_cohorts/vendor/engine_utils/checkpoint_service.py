import time
from collections import OrderedDict, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

from pagination_utils import paginate_document
from utils import save_results, get_latest_engine_results, BodyTooLargeError


class WriteBehindResultsCache:
    """
    A simple LRU cache implemented using an OrderedDict.
    Supports lazy-loading and lazy storing (write-behind).
    Either provide engine_name to use default storer and loader or overwrite them providing custom loader or storer

    When a key is updated via put(), it is marked as dirty.
    Dirty keys are tracked separately for change detection.
    Additionally, if the cache exceeds its capacity,
    the evicted (dirty) entry is added to drop_on_flush,
    which holds evicted entries pending persistence.

    The flush_dirty_entries() method persists all dirty entries,
    including those evicted.
    """
    def default_loader(self, ctx_id):
        if self.api_url is None or self.analytics_token is None:
            raise RuntimeError('No API URL or analytics token')
        return load_result(self.api_url, self.analytics_token, self.engine_name, ctx_id)


    def default_storer(self, ctx_id, result):
        if self.api_url is None or self.analytics_token is None:
            raise RuntimeError('No API URL or analytics token')
        return flush_result(self.api_url, self.analytics_token, ctx_id, result)

    def __init__(self, capacity: int, engine_name=None,analytics_token=None, api_url=None, loader=None, storer=None, ):
        self.analytics_token = analytics_token
        self.engine_name = engine_name
        self.api_url = api_url
        if engine_name is None and storer is None and loader is None:
            raise AttributeError("You must specify either engine_name to use default loader and storer or loader and storer separately")

        self.capacity = capacity
        self.cache = OrderedDict()
        if loader is not None:
            self.loader = loader  # Function(key) -> value
        else:
            self.loader = self.default_loader
        if storer is not None:
            self.storer = storer  # Function(key, value) -> None
        else:
            self.storer = self.default_storer
        self.dirty_keys = set()  # Keys that have been modified since the last flush.
        self.drop_on_flush = {}  # Holds evicted dirty entries: key -> value.
        self._lock = threading.Lock()  # <-- here

    def get(self, key, default=None):
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        elif self.loader:
            start = time.time()
            value = self.loader(key)
            end = time.time()
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Loading key {key} took {end - start:.4f} seconds")
            if value is not None:
                self.cache[key] = value
                if len(self.cache) > self.capacity:
                    self._evict()
                return value
        return default

    def put(self, key, value):
        # If put is called, just assume that it has changed
        num_dirty_keys = len(self.dirty_keys)
        self.dirty_keys.add(key)
        if num_dirty_keys != len(self.dirty_keys):
            print(
                f"{time.strftime('%Y-%m-%d %H:%M:%S')} {key} got dirty, total number of cached keys is {len(self.cache)}, total number of dirty keys is {len(self.dirty_keys)}")
        self.cache[key] = value
        self.cache.move_to_end(key)
        if len(self.cache) > self.capacity:
            self._evict()

    def _evict(self):

        evicted_key, evicted_val = self.cache.popitem(last=False)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Cache size exceeded, evicting  key {evicted_key}")
        # Only if the evicted key was marked as dirty, add it to drop_on_flush.
        if evicted_key in self.dirty_keys:
            self.drop_on_flush[evicted_key] = evicted_val
            # If storer is available, flush immediately.
            if self.storer:
                start = time.time()
                self.storer(evicted_key, evicted_val)
                end = time.time()
                print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Storing key {evicted_key} took {end - start:.4f} seconds")
                self.dirty_keys.discard(evicted_key)
                del self.drop_on_flush[evicted_key]

    def items(self):
        return self.cache.items()

    def to_dict(self):
        return dict(self.cache)

    def clear(self):
        self.cache.clear()
        self.dirty_keys.clear()
        self.drop_on_flush.clear()

    def flush_dirty_entries(self):
        """
        Persist all dirty entries concurrently while safely removing them
        from both dirty_keys and drop_on_flush.
        """
        if not self.storer:
            raise ValueError("no storer provided")

        # Snapshot everything under lock
        with self._lock:
            in_cache = {k: self.cache[k] for k in self.dirty_keys if k in self.cache}
            evicted = dict(self.drop_on_flush)
            keys_to_flush = set(in_cache) | set(evicted)

        def _store(key):
            value = in_cache.get(key, evicted.get(key))
            if value is None:
                return
            self.storer(key, value)
            # Remove from tracking under lock
            with self._lock:
                self.dirty_keys.discard(key)
                self.drop_on_flush.pop(key, None)

        # Concurrently persist
        with ThreadPoolExecutor() as executor:
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Start flushing entries concurrently")

            futures = [executor.submit(_store, key) for key in keys_to_flush]
            for future in as_completed(futures):
                # Propagate exceptions if any
                future.result()
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Workers have finished storing entries")


def load_checkpoint(api_url: str, analytics_token: str, engine_name, fresh_start: bool, processed_objects_keys,
                    checkpoint_context_id="central_checkpoint"):
    """Loads a minimal checkpoint from persistent storage to resume processing."""

    if not isinstance(processed_objects_keys, list):
        raise TypeError("processed_objects_keys must be a list")
    last_object_id_global, processed_statement_count, processed_objects = None, 0, defaultdict(lambda: dict())
    try:
        if fresh_start:
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Starting without previous loading previous results")
            return last_object_id_global, processed_statement_count, processed_objects
        checkpoint = get_latest_engine_results(api_url, analytics_token, engine_name=engine_name,
                                               context_id=checkpoint_context_id)
        if checkpoint:
            last_object_id_global = checkpoint.get("last_object_id")
            processed_statement_count = checkpoint.get("processed_statement_count", 0)

            processed_objects = {key: value for key in processed_objects_keys if
                                 (value := checkpoint.get(key, None)) is not None}
            print(
                f"{time.strftime('%Y-%m-%d %H:%M:%S')} Loaded checkpoint with ${processed_objects_keys} from central results.")
        else:
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} No checkpoint found; starting fresh.")
    except Exception as e:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Error loading checkpoint:", e)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Starting fresh.")
    return last_object_id_global, processed_statement_count, processed_objects


def flush_result(api_url: str, analytics_token: str, context_id: str, result: dict):
    """
    Flushes raw scores and blueprint properties for each blueprint to persistent storage.
    Each blueprint is stored under a context_id 'blueprint_<blueprint_id>'.
    """
    result_time = int(time.time())
    payload = {
        "time": result_time,
        "context_id": context_id,
        "result": result
    }

    try:
        save_results(api_url, analytics_token, payload)
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Stored result for context_id {context_id} at {result_time}.")
    except BodyTooLargeError as err:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} body was too large: {err}")

        pages = paginate_document(payload, precalculated_body_size=err.body_size)

        for page in pages:
            payload = page
            save_results(api_url, analytics_token, payload)
            print(
                f"{time.strftime('%Y-%m-%d %H:%M:%S')} Stored result page for context_id {context_id} at {result_time}.")


def flush_checkpoint(api_url: str, analytics_token: str, last_object_id_global, processed_statement_count,
                     processed_objects, checkpoint_context_id="central_checkpoint"):
    """Flushes a minimal checkpoint to persistent storage."""
    checkpoint_payload = {
        "time": int(time.time()),
        "context_id": checkpoint_context_id,
        "result": {
            "last_object_id": last_object_id_global,
            "processed_statement_count": processed_statement_count,
            **processed_objects
        }
    }
    try:
        save_results(api_url, analytics_token, checkpoint_payload)
        print(
            f"{time.strftime('%Y-%m-%d %H:%M:%S')} Flushed checkpoint (with all ${processed_objects.keys()}) to central results.")
    except BodyTooLargeError as err:
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} body was too large: {err}")

        pages = paginate_document(checkpoint_payload, precalculated_body_size=err.body_size)

        for page in pages:
            payload = page
            save_results(api_url, analytics_token, payload)
            print(
                f"{time.strftime('%Y-%m-%d %H:%M:%S')} Flushed page of checkpoint (with all ${processed_objects.keys()}) to central results.")


def load_previous_results(api_url, analytics_token, engine_name: str, context_id: str):
    result = get_latest_engine_results(api_url, analytics_token, engine_name,
                                       context_id=context_id)
    return result


def load_result(api_url: str, analytics_token: str, engine_name, context_id: str):
    """
    Loads raw scores and blueprint properties for each blueprint from persistent storage.
    Each blueprint is stored under a context_id 'blueprint_<blueprint_id>'.
    """
    result = get_latest_engine_results(api_url, analytics_token, engine_name, context_id=context_id)
    if result:
        return result
    return None
