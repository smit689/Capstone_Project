from __future__ import annotations

import math
from urllib.parse import urlsplit

import httpx

from self_healing_cicd.settings import Settings


class TrafficHealthError(RuntimeError):
    pass


class TrafficHealthAdapter:
    def __init__(self, settings: Settings, *, client: httpx.Client | None = None) -> None:
        url = settings.traffic_api_url
        if not url:
            raise TrafficHealthError("Set SHCICD_TRAFFIC_API_URL to the verified demo service")
        try:
            parsed = urlsplit(url)
            valid_url = (
                parsed.scheme in {"http", "https"}
                and bool(parsed.hostname)
                and parsed.username is None
                and parsed.password is None
                and parsed.path in {"", "/"}
                and not parsed.query
                and not parsed.fragment
                and parsed.port != 0
            )
        except ValueError as exc:
            raise TrafficHealthError("Invalid traffic service URL") from exc
        if not valid_url:
            raise TrafficHealthError("Traffic service URL must be a plain HTTP(S) origin")

        self._url = url.rstrip("/") + "/traffic"
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=5.0, follow_redirects=False)

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def is_healthy(self) -> bool:
        try:
            response = self._client.get(self._url, follow_redirects=False)
        except httpx.RequestError as exc:
            raise TrafficHealthError("Traffic service request failed") from exc
        if response.status_code != 200:
            return False
        try:
            payload = response.json()
        except ValueError as exc:
            raise TrafficHealthError("Traffic service returned invalid JSON") from exc
        if not isinstance(payload, dict):
            raise TrafficHealthError("Traffic service returned invalid data")
        segment = payload.get("segment")
        speed = payload.get("speed_kmh")
        if (
            not isinstance(segment, str)
            or not segment
            or type(speed) not in (int, float)
            or not 0 <= speed <= 200
            or not math.isfinite(speed)
        ):
            raise TrafficHealthError("Traffic service returned invalid data")
        return True