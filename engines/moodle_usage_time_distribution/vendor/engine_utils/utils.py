import time

import orjson
import requests
from requests.adapters import HTTPAdapter

from pagination_utils import combine_pages, MAX_BODY_SIZE, get_bson_serialized_size

PAGE_SIZE = 1000

PROCESSED_STATEMENTS = 0
last_fetching_time = time.time()

session = requests.Session()
session.mount("https://", HTTPAdapter(pool_connections=10, pool_maxsize=10))


# ----- Utility Functions -----
class BodyTooLargeError(Exception):
    """
     Raised when the serialized request body exceeds MAX_BODY_SIZE.

     Attributes:
         body_size (int): Size of the request body in bytes.
         max_body_size (int): Maximum allowed size in bytes.
     """

    def __init__(self, body_size: int, max_body_size: int):
        self.body_size = body_size
        self.max_body_size = max_body_size
        message = (
            f"Request body size ({self.body_size} bytes) exceeds "
            f"maximum allowed ({self.max_body_size} bytes)."
        )
        super().__init__(message)


def get_statements_page(api_url, analytics_token, last_object_id=None, retries=10,
                        additional_filters: dict = None):
    global PROCESSED_STATEMENTS
    global last_fetching_time
    print("{date} Loaded {num} statements".format(date=time.strftime("%Y-%m-%d %H:%M:%S"), num=PROCESSED_STATEMENTS))
    payload = (
        {"page_size": PAGE_SIZE, "last_object_id": last_object_id}
        if last_object_id
        else {"page_size": PAGE_SIZE}
    )
    attempt = 0

    if additional_filters:
        payload.update(additional_filters)
    while attempt <= retries:
        try:
            start_time = time.time()  # Start measuring fetch time
            processing_time = time.time() - last_fetching_time
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Time since last result fetch: {processing_time:.3f} seconds.")
            response = session.post(
                f"{api_url}/api/v1/provider/data",
                headers={"Authorization": f"Basic {analytics_token}"},
                json=payload,
                timeout=100  # optional: set a timeout for the request
            )
            fetch_duration = time.time() - start_time  # Calculate fetch time
            last_fetching_time = time.time()
            response.raise_for_status()
            print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Fetch took {fetch_duration:.3f} seconds.")

            payload = response.json()
            page = payload.get("statements", [])
            PROCESSED_STATEMENTS += len(page)
            return page

        except requests.exceptions.RequestException as e:
            print(e)
            print_response(e)

            attempt += 1
            wait_time = 2 ** attempt  # Exponential backoff: wait longer each retry
            print(
                f"{time.strftime('%Y-%m-%d %H:%M:%S')} Attempt {attempt}/{retries}: Retrying in {wait_time} seconds...")
            time.sleep(wait_time)

            if attempt > retries:
                raise Exception("Max retries reached. Could not retrieve data.")


def get_latest_engine_results(api_url, analytics_token, engine_name, context_id):
    """
    Loads the latest engine results by traversing all pages for the given context_id.

    It first calls get_existing_results (assumed to be available) with the original context_id.
    If the returned result (for the given engine_name) contains pagination flags (keys
    like "has_more_<field>_entries"), then it loads consecutive pages by appending the suffix
    "_page_1", "_page_2", etc. When all pages have been loaded, it calls combine_pages to merge
    them into a single result and returns that.

    Args:
      api_url (str): Base API URL.
      analytics_token (str): Authentication token.
      engine_name (str): Name of the engine.
      context_id (str): The original context identifier.

    Returns:
      dict or None: The combined result if found; otherwise, None.
    """

    def get_results(ctx=context_id):
        return get_existing_results(api_url, analytics_token, engine_name=engine_name, context_id=ctx,
                                    page_size=1)

    pages = []

    # Load first page.
    results = get_results()
    engine_results = results.get("results", {}).get(engine_name, [])
    first_page = None
    for r in engine_results:
        if r.get("context_id") == context_id:
            first_page = r
            break
    if first_page is None:
        return None
    pages.append(first_page)

    # Determine if the page is paginated by checking for any "has_more_" flag.
    paginated_field = None
    for key in first_page.get("result", {}):
        if key.startswith("has_more_") and key.endswith("_entries"):
            paginated_field = key[len("has_more_"):-len("_entries")]
            break
    if paginated_field is None:
        # No pagination detected.
        return first_page.get("result", {})

    # Load subsequent pages until the pagination flag is no longer present.
    page_index = 1
    while True:
        next_context_id = f"{context_id}_page_{page_index}"
        next_results = get_results(next_context_id)
        next_engine_results = next_results.get("results", {}).get(engine_name, [])
        next_page = None
        for r in next_engine_results:
            if r.get("context_id") == next_context_id:
                next_page = r
                break
        if not next_page:
            break
        pages.append(next_page)
        # If the next page does not contain the pagination flag, stop.
        if not next_page.get("result", {}).get(f"has_more_{paginated_field}_entries", False):
            break
        page_index += 1

    combined_doc = combine_pages(pages)
    return combined_doc.get("result", {})


def get_existing_results(api_url, analytics_token, engine_name=None, context_id=None, page_size=None, retries=10,
                         engine_filters: dict = None):
    payload = (
        {"context_id": context_id}
        if context_id
        else {}
    )

    if page_size:
        payload["page_size"] = page_size

    if engine_name:
        payload["name"] = engine_name
    if engine_filters:
        payload.update(engine_filters)

    attempt = 0
    while attempt <= retries:
        try:
            response = session.post(
                f"{api_url}/api/v1/provider/results",
                json=payload,
                headers={"Authorization": f"Basic {analytics_token}"},
            )
            response.raise_for_status()
            data = response.json()
            return data
        except requests.exceptions.RequestException as e:
            print(e)
            print_response(e)

            attempt += 1
            wait_time = 2 ** attempt  # Exponential backoff: wait longer each retry
            print(
                f"{time.strftime('%Y-%m-%d %H:%M:%S')} Attempt {attempt}/{retries}: Retrying in {wait_time} seconds...")
            time.sleep(wait_time)

        if attempt > retries:
            raise Exception("Max retries reached. Could not retrieve data.")


def print_response(e: requests.exceptions.RequestException):
    # Safely get the Response object (or None)
    resp = getattr(e, 'response', None)

    # Safely get the raw content (bytes) if present
    content = getattr(resp, 'content', None)

    if content:
        # If it’s bytes, you can print directly or decode:
        print(content)
        # or, if you expect text:
        # print(content.decode(resp.encoding or 'utf-8', errors='replace'))
    else:
        print("No response content available.")


def save_results(api_url, analytics_token, results, retries=10):
    attempt = 0
    body = orjson.dumps(results)
    req = requests.Request("POST", f"{api_url}/api/v1/provider/store-result",
                           headers={"Authorization": f"Basic {analytics_token}", "Content-Type": "application/json"},
                           data=body)
    prepared = req.prepare()
    # As json and BSON sizes have significant differences in sizes, resort to bson (which is overhead) in the try part belog
    # JSON size: 13599105 bytes
    # BSON size: 16955886 bytes

    if len(prepared.body) >= MAX_BODY_SIZE:
        raise BodyTooLargeError(
            body_size=len(prepared.body),
            max_body_size=MAX_BODY_SIZE,
        )

    while attempt <= retries:
        try:
            response = session.send(prepared)

            if response.ok:
                return response
            response.raise_for_status()

        except requests.exceptions.RequestException as e:
            print(e)
            bson_size = get_bson_serialized_size(results)
            if bson_size >= MAX_BODY_SIZE:
                raise BodyTooLargeError(
                    body_size=len(prepared.body),
                    max_body_size=MAX_BODY_SIZE,
                )
            print_response(e)

            attempt += 1
            wait_time = 2 ** attempt  # Exponential backoff: wait longer each retry
            print(
                f"{time.strftime('%Y-%m-%d %H:%M:%S')} Attempt {attempt}/{retries}: Retrying in {wait_time} seconds...")
            time.sleep(wait_time)

            if attempt > retries:
                raise Exception("Max retries reached. Could not retrieve data.")
