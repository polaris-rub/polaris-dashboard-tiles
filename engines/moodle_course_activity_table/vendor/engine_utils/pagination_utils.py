import copy
import json
import math
from bson import BSON, encode
from pymongo import has_c

MEGABYTE = 1024 * 1024
MAX_BODY_SIZE = 14 * MEGABYTE
import orjson

def get_bson_serialized_size(obj):
    """
    Serializes the given object to BSON (using the C extension) and returns its size in bytes.
    """
    if not has_c():
        # warn or fall back if the C extension isn’t available
        # e.g. logging.warning("BSON C extension not installed; encoding will be slower")
        pass

    # check_keys=False skips the extra validation of field names for maximum speed
    bson_bytes = encode(obj, check_keys=False)
    return len(bson_bytes)

def get_json_serialized_size(obj):
    """
    Serializes the given object to JSON and returns its size in bytes.
    """
    if isinstance(obj, list):
        # Wrap list in dict as bson serialization does not support lists on top level
        return get_bson_serialized_size({"t": obj})
    return get_bson_serialized_size(obj)


def document_fits_limit(doc, max_size=MAX_BODY_SIZE):
    """
    Returns True if the JSON-serialized document is within max_size bytes.
    """
    return get_json_serialized_size(doc) <= max_size


# ----- Helper Functions -----

def create_chunk_from_remaining(remaining, count, value_type, original_value):
    """
    Given a list of remaining items (ordered), returns a chunk of the appropriate type.

    Args:
      remaining: Ordered list of items (for dict: keys; for list: items).
      count: Number of items to take.
      value_type: One of dict or list.
      original_value: The full original container (used for dict lookup).

    Returns:
      The chunk in the same type as the original container.
    """
    if value_type is dict:
        keys = remaining[:count]
        return {k: original_value[k] for k in keys}
    elif value_type is list:
        return remaining[:count]
    else:
        raise ValueError("Unsupported container type.")


def candidate_doc_with_chunk(doc, field, candidate_chunk):
    """
    Returns a new document where doc["result"][field] is replaced with candidate_chunk.
    """
    new_doc = dict(doc)  # shallow copy of the document
    new_result = dict(doc.get("result", {}))
    new_result[field] = candidate_chunk
    new_doc["result"] = new_result
    return new_doc




# ----- Dynamic Pagination Function with Overhead Consideration -----

def paginate_document(doc, precalculated_body_size=None, max_size=MAX_BODY_SIZE, max_size_security_distance=MEGABYTE):
    """
    Splits the largest container field in doc["result"] into pages, adapting chunk sizes dynamically
    based on actual serialized size to fit each page within max_size, while minimizing repeated full serialization.
    """
    result = doc.get("result", {})
    candidate_fields = {k: v for k, v in result.items() if isinstance(v, (dict, list))}
    if not candidate_fields:
        return [doc]

    # Identify the largest field and compute overhead
    field_sizes = {k: get_json_serialized_size(v) for k, v in candidate_fields.items()}
    largest_field = max(field_sizes, key=field_sizes.get)
    largest_value = candidate_fields[largest_field]
    #full_size = precalculated_body_size if precalculated_body_size is not None else get_json_serialized_size(doc)
    result_without_value = {k: copy.deepcopy(v) for k,v in result.items() if k != largest_field}#{... extract key values where key is not largest field }
    result_without_value[largest_field] = []
    doc_without_value ={k: copy.deepcopy(v) for k,v in doc.items() if k != 'result'}
    doc_without_value['result'] = result_without_value
    doc_without_value[f"has_more_{largest_field}_entries"] = True
    doc_without_value["context_id"] =doc_without_value.get("context_id","") + "_page_000"
    overhead_size = get_json_serialized_size(doc_without_value)
    threshold = max_size - max_size_security_distance - overhead_size
    if threshold <= 0:
        raise ValueError("Non-splittable part exceeds size limit.")

    # Flatten the largest field into an ordered list of (key, value) pairs or items
    if isinstance(largest_value, dict):
        items = list(largest_value.items())
    elif isinstance(largest_value, list):
        items = [(None, x) for x in largest_value]
    else:
        raise ValueError("Unsupported container type.")


    total_items = len(items)
    estimated_pages = max(1, math.ceil(field_sizes[largest_field] / threshold))
    page_size = max(1, math.floor(total_items / estimated_pages))

    pages = []
    start = 0
    page_index = 0

    while start < total_items:
        end = min(total_items, start + page_size)

        # Adjust chunk until it fits
        while True:
            slice_items = items[start:end]
            if isinstance(largest_value, dict):
                chunk = dict(slice_items)
            elif isinstance(largest_value, list):
                chunk = [value for _, value in slice_items]
            else:
                raise ValueError("Unsupported container type.")

            new_doc = dict(doc)
            new_result = dict(result)
            new_result[largest_field] = chunk
            if end < total_items:
                new_result[f"has_more_{largest_field}_entries"] = True
            else:
                new_result.pop(f"has_more_{largest_field}_entries", None)
            new_doc["result"] = new_result
            if page_index > 0:
                new_doc["context_id"] = f"{doc.get('context_id')}_page_{page_index}"

            size = get_json_serialized_size(new_doc)
            if size <= threshold:
                break

            # If single item too large, no further split possible
            if end - start <= 1:
                raise ValueError(f"Item too large to fit in a single page: {slice_items[0]}")

            # Halve chunk size and retry
            page_size = max(1, (end - start) // 2)
            end = start + page_size

        # Append finalized page
        pages.append(new_doc)

        used = end - start
        remaining = total_items - end

        # Adapt next page_size based on utilization
        if remaining > 0:
            utilization = size / threshold
            if utilization < 0.9:
                scale = threshold / size
                page_size = min(remaining, max(1, int(math.ceil(used * scale))))
            else:
                page_size = used
        start = end
        page_index += 1

    return pages

# ----- Reverse Pagination (Combine Pages) -----

def combine_pages(pages):
    """
    Recombines a list of paginated documents (produced by paginate_document)
    into the original document.

    The function identifies the container field that was paginated by looking for
    a flag of the form "has_more_<field>_entries". Then it merges the container's
    values from each page (using dictionary update for dicts, list concatenation for lists). Pagination flags are removed and the original context_id
    is restored.

    Args:
      pages (list of dict): List of paginated documents.

    Returns:
      dict: The recombined document.
    """
    if not pages:
        return None
    combined_doc = dict(pages[0])
    combined_result = dict(combined_doc.get("result", {}))

    # Identify the paginated field by scanning for a flag.
    paginated_field = None
    for page in pages:
        for key in page.get("result", {}):
            if key.startswith("has_more_") and key.endswith("_entries"):
                # Extract the field name.
                paginated_field = key[len("has_more_"):-len("_entries")]
                break
        if paginated_field is not None:
            break
    # If no flag is found, assume the first container field.
    if paginated_field is None:
        for key, value in combined_result.items():
            if isinstance(value, (dict, list)):
                paginated_field = key
                break
    if paginated_field is None:
        return combined_doc

    # Merge the container values from all pages.
    if isinstance(combined_result[paginated_field], dict):
        combined_container = {}
        for page in pages:
            page_container = page.get("result", {}).get(paginated_field, {})
            combined_container.update(page_container)
        combined_result[paginated_field] = combined_container
    elif isinstance(combined_result[paginated_field], list):
        combined_container = []
        for page in pages:
            page_container = page.get("result", {}).get(paginated_field, [])
            combined_container.extend(page_container)
        combined_result[paginated_field] = combined_container
    elif isinstance(combined_result[paginated_field], set):
        raise ValueError("Unsupported container type.")
    # Remove pagination flags.
    keys_to_remove = [k for k in combined_result if k.startswith("has_more_") and k.endswith("_entries")]
    for k in keys_to_remove:
        combined_result.pop(k, None)

    combined_doc["result"] = combined_result
    # Restore original context_id.
    combined_doc["context_id"] = pages[0].get("context_id", "")
    return combined_doc
