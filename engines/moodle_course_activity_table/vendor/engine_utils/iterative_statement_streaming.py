import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from checkpoint_service import flush_checkpoint, load_checkpoint, WriteBehindResultsCache, \
    load_result, flush_result
from utils import get_statements_page

# Global state variables
last_object_id_global = None
processed_statement_count = 0


def stream_statements(analytics_token: str, api_url: str, fresh_start: bool, types_of_objects: [str], engine_name: str,
                      process_statement: Callable[[WriteBehindResultsCache, dict], dict | None],
                      statement_filter: dict = None, lru_capacity=500, checkpoint_threshold=1000000,
                      checkpoint_context_id="central_checkpoint"
                      ):
    global last_object_id_global, processed_statement_count

    def flush():
        flush_checkpoint(api_url, analytics_token, last_object_id_global, processed_statement_count,
                         processed_objects, checkpoint_context_id)

    def store_fun(context_id: str, result: dict):
        return flush_result(api_url, analytics_token, context_id, result)

    def load_fun(context_id: str):
        return load_result(api_url, analytics_token, engine_name, context_id)

    results_cache = WriteBehindResultsCache(lru_capacity, None, loader=load_fun, storer=store_fun)
    last_object_id_global, processed_statement_count, processed_objects = load_checkpoint(api_url, analytics_token,
                                                                                          engine_name, fresh_start,
                                                                                          types_of_objects,
                                                                                          checkpoint_context_id)
    current_chunk_statement_count = 0

    def is_sorted(arr):
        is_ordered = [arr[i]["_id"] <= arr[i + 1]["_id"] for i in range(len(arr) - 1)]
        return all(is_ordered)

    executor = ThreadPoolExecutor(max_workers=1)  # Only for async fetching
    page_statements = get_statements_page(api_url, analytics_token, last_object_id_global,
                                          additional_filters=statement_filter)
    while True:

        if not page_statements or len(page_statements) == 0:
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} No more statements available.")
            results_cache.flush_dirty_entries()
            flush()
            break
        else:
            last_id = page_statements[-1]["_id"]

        next_future = executor.submit(get_statements_page, api_url, analytics_token, last_id, retries=10,
                                      additional_filters=statement_filter)
        assert is_sorted(page_statements)
        # Prefetch next page concurrently
        start = time.time()
        for stmt in page_statements:
            affected_object_ids = process_statement(results_cache, stmt)
            if affected_object_ids is not None:
                if not isinstance(affected_object_ids, dict):
                    raise TypeError("affected_object_ids must be a dict")
                for object_type, object_ids in affected_object_ids.items():
                    processed_objects.setdefault(object_type, {})
                    if object_ids is None:
                        continue
                    if not isinstance(object_ids, list):
                        raise TypeError(f"Object type {object_type} is not a list")
                    for object_id in object_ids:
                        previous_statement_id = processed_objects[object_type].get(object_id, {}).get("last_object_id",
                                                                                                      None)
                        new_statement_id = stmt["_id"]
                        if previous_statement_id is not None and previous_statement_id > new_statement_id:
                            raise ValueError(
                                f"Trying to process statements in wrong order id {new_statement_id} is older than {previous_statement_id}")
                        processed_objects[object_type][object_id] = {"last_object_id": new_statement_id}
            processed_statement_count += 1
            current_chunk_statement_count += 1
        print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Processing of statements took {time.time() - start:.3f} seconds")
        last_object_id_global = last_id
        # Periodically flush all dirty entries in the caches.
        if current_chunk_statement_count >= checkpoint_threshold:
            results_cache.flush_dirty_entries()
            flush()
            current_chunk_statement_count = 0
        page_statements = next_future.result()
