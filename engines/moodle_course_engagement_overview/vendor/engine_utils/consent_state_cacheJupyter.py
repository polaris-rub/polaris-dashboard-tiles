import json
import os
import re

from .consent_state_cache import *


def read_broken_json(filepath):
    with open(filepath, "r", encoding="utf-8") as file:
        content = file.read()

    content = "[" + content + "]"
    content = re.sub(r"}\s*\n\s*{", "},\n{", content)

    return json.loads(content)


def _safe_group_filename(group_name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", group_name)


def fetch_consent_state_raw(api_url: str, analytics_token: str, params: dict, timeout: int = 20):
    """
    Local replacement for the remote API call.

    Reads from:
        consents/<group_id>.json
        consents/<id>.json

    File content must match the real endpoint response, e.g.
    [
      {"pseudonym": "8-polaris-id@polaris.com", "since": "2026-03-18T13:59:44.277Z"}
    ]
    """
    os.makedirs("consents", exist_ok=True)

    lookup_key = params.get("group_id") or params.get("id")
    if not lookup_key:
        raise ValueError("Expected either 'group_id' or 'id' in params")

    filepath = os.path.join("consents", f"{_safe_group_filename(lookup_key)}.json")

    if not os.path.exists(filepath):
        return []

    try:
        with open(filepath, encoding="utf-8") as json_file:
            data = json.load(json_file)
    except ValueError:
        data = read_broken_json(filepath)

    return data