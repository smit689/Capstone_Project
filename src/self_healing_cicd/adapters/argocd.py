from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Self
from urllib.parse import urlsplit

import httpx

from self_healing_cicd.settings import Settings


class ArgoCDAdapterError(RuntimeError):
    pass


class ArgoCDConfigurationError(ArgoCDAdapterError):
    pass


class ArgoCDAuthenticationError(ArgoCDAdapterError):
    pass


@dataclass(frozen=True)
class ArgoApplication:
    name: str
    health: str
    sync: str


class ArgoCDAdapter:
    def __init__(self, settings: Settings, *, client: httpx.Client | None = None) -> None:
        url = settings.argocd_url
        token = settings.argocd_token
        if not url:
            raise ArgoCDConfigurationError("Set SHCICD_ARGOCD_URL in local .env")
        if token is None or not token.get_secret_value():
            raise ArgoCDConfigurationError("Set SHCICD_ARGOCD_TOKEN in local .env")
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
                and (
                    parsed.scheme == "https"
                    or parsed.hostname in {"localhost", "127.0.0.1", "::1"}
                )
            )
        except ValueError as exc:
            raise ArgoCDConfigurationError("Invalid Argo CD URL") from exc
        if not valid_url:
            raise ArgoCDConfigurationError(
                "Argo CD requires HTTPS or a local HTTP origin"
            )

        self._url = url.rstrip("/")
        self._headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {token.get_secret_value()}",
        }
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=10.0, follow_redirects=False)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def get_applications(self) -> list[ArgoApplication]:
        try:
            response = self._client.get(
                f"{self._url}/api/v1/applications",
                headers=self._headers,
                follow_redirects=False,
            )
        except httpx.RequestError as exc:
            raise ArgoCDAdapterError("Argo CD API request failed") from exc
        if response.status_code in {401, 403}:
            raise ArgoCDAuthenticationError("Argo CD denied read access")
        try:
            response.raise_for_status()
            payload = response.json()
        except httpx.HTTPStatusError as exc:
            raise ArgoCDAdapterError(
                f"Argo CD API returned HTTP {response.status_code}"
            ) from exc
        except ValueError as exc:
            raise ArgoCDAdapterError("Argo CD API returned invalid JSON") from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
            raise ArgoCDAdapterError("Argo CD response is missing the applications list")

        applications: list[ArgoApplication] = []
        for item in payload["items"]:
            if not isinstance(item, dict):
                raise ArgoCDAdapterError("Argo CD returned an invalid application")
            metadata = item.get("metadata")
            status = item.get("status")
            health = status.get("health") if isinstance(status, dict) else None
            sync = status.get("sync") if isinstance(status, dict) else None
            name = metadata.get("name") if isinstance(metadata, dict) else None
            health_status = health.get("status") if isinstance(health, dict) else None
            sync_status = sync.get("status") if isinstance(sync, dict) else None
            if (
                not isinstance(name, str)
                or not re.fullmatch(r"[A-Za-z0-9._-]{1,253}", name)
                or name in {".", ".."}
                or not isinstance(health_status, str)
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", health_status)
                or not isinstance(sync_status, str)
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", sync_status)
            ):
                raise ArgoCDAdapterError("Argo CD returned invalid application status data")
            applications.append(
                ArgoApplication(name=name, health=health_status, sync=sync_status)
            )
        return applications
