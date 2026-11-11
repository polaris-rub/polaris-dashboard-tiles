import time
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Optional

import isodate
import requests
from requests.adapters import HTTPAdapter

session = requests.Session()
session.mount("https://", HTTPAdapter(pool_connections=10, pool_maxsize=10))


def fetch_consent_state_raw(api_url: str, analytics_token: str, params: dict, timeout: int = 20, retries: int = 10):
    url = f"{api_url.rstrip('/')}/api/v1/provider/analytics-tokens/user-consents/by-verb-group"
    attempt = 0

    while attempt <= retries:
        try:
            response = session.get(
                url,
                headers={"Authorization": f"Basic {analytics_token}"},
                params=params,
                timeout=timeout,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            attempt += 1
            if attempt > retries:
                raise Exception("Max retries reached. Could not retrieve data.") from e
            time.sleep(2 ** attempt)


class ConsentStateCache:
    def __init__(self, capacity: int = 500, ttl_seconds: int = 5):
        self.capacity = capacity
        self.ttl_seconds = ttl_seconds
        self._cache = OrderedDict()

    def get(self, key, default=None):
        entry = self._cache.get(key)
        if entry is None:
            return default

        expires_at = entry["expires_at"]
        if time.time() >= expires_at:
            self._cache.pop(key, None)
            return default

        self._cache.move_to_end(key)
        return entry["value"]

    def put(self, key, value):
        self._cache[key] = {
            "value": value,
            "expires_at": time.time() + self.ttl_seconds,
        }
        self._cache.move_to_end(key)

        while len(self._cache) > self.capacity:
            self._cache.popitem(last=False)

    def clear(self):
        self._cache.clear()


class ConsentStateService:
    """
    Caches consent records per verb group for 5 seconds.

    Expected endpoint response format:
    [
        {
            "pseudonym": "8-polaris-id@polaris.com",
            "since": "2026-03-18T13:59:44.277Z"
        },
        ...
    ]
    """

    def __init__(
            self,
            api_url: str,
            analytics_token: str,
            ttl_seconds: int = 5,
            capacity: int = 500,
            timeout: int = 20,
    ):
        self.api_url = api_url.rstrip("/")
        self.analytics_token = analytics_token
        self.timeout = timeout
        self.cache = ConsentStateCache(capacity=capacity, ttl_seconds=ttl_seconds)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Basic {self.analytics_token}",
        }

    def _build_cache_key(
            self,
            verb_group_id: Optional[str] = None,
            group_id: Optional[str] = None,
    ) -> tuple[str, str]:
        if verb_group_id:
            return "id", verb_group_id
        if group_id:
            return "group_id", group_id
        raise ValueError("Either verb_group_id or group_id must be provided")

    def _build_params(
            self,
            verb_group_id: Optional[str] = None,
            group_id: Optional[str] = None,
    ) -> dict[str, str]:
        if verb_group_id:
            return {"id": verb_group_id}
        if group_id:
            return {"group_id": group_id}
        raise ValueError("Either verb_group_id or group_id must be provided")

    def _fetch_raw(
            self,
            verb_group_id: Optional[str] = None,
            group_id: Optional[str] = None,
    ) -> Any:
        params = self._build_params(verb_group_id=verb_group_id, group_id=group_id)
        return fetch_consent_state_raw(
            api_url=self.api_url,
            analytics_token=self.analytics_token,
            params=params,
            timeout=self.timeout,
        )

    def _normalize_response(self, response_json: Any) -> dict[str, str]:
        """
        Converts endpoint response into:
        {
            pseudonym: since_timestamp_string
        }
        """
        if not isinstance(response_json, list):
            raise ValueError(f"Expected list response, got: {type(response_json).__name__}")

        normalized = {}

        for entry in response_json:
            if not isinstance(entry, dict):
                continue

            pseudonym = entry.get("pseudonym")
            since = entry.get("since")

            if isinstance(pseudonym, str) and pseudonym.strip() and isinstance(since, str) and since.strip():
                normalized[pseudonym] = since

        return normalized

    def get_consent_map(
            self,
            verb_group_id: Optional[str] = None,
            group_id: Optional[str] = None,
            force_refresh: bool = False,
    ) -> dict[str, str]:
        cache_key = self._build_cache_key(
            verb_group_id=verb_group_id,
            group_id=group_id,
        )

        if not force_refresh:
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached

        response_json = self._fetch_raw(
            verb_group_id=verb_group_id,
            group_id=group_id,
        )
        consent_map = self._normalize_response(response_json)
        self.cache.put(cache_key, consent_map)
        return consent_map


class ConsentChecker:
    def __init__(self, consent_state_service: ConsentStateService, group_id: str):
        self.consent_state_service = consent_state_service
        self.group_id = group_id

    def _normalize_timestamp(self, value: Any) -> Optional[datetime]:
        if value is None:
            return None

        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, (int, float)):
            dt = datetime.fromtimestamp(value, tz=timezone.utc)
        elif isinstance(value, str):
            raw = value.strip()
            if not raw:
                return None
            try:
                dt = isodate.parse_datetime(raw)
            except Exception:
                return None
        else:
            return None

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.astimezone(timezone.utc)

    def get_consent_since(self, user_id: str) -> Optional[datetime]:
        consent_map = self.consent_state_service.get_consent_map(group_id=self.group_id)
        since_raw = consent_map.get(user_id)
        return self._normalize_timestamp(since_raw)

    def is_consented(self, user_id: str, timestamp: Any) -> bool:
        consent_since = self.get_consent_since(user_id)
        provided_at = self._normalize_timestamp(timestamp)

        if consent_since is None or provided_at is None:
            return False

        return provided_at >= consent_since