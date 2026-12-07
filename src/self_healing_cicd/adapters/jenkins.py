from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self
from urllib.parse import quote

import httpx

from self_healing_cicd.settings import Settings


class JenkinsAdapterError(RuntimeError):
    pass


class JenkinsConfigurationError(JenkinsAdapterError):
    pass


class JenkinsAuthenticationError(JenkinsAdapterError):
    pass


@dataclass(frozen=True)
class JenkinsJob:
    name: str
    color: str | None


class JenkinsAdapter:
    def __init__(self, settings: Settings, *, client: httpx.Client | None = None) -> None:
        if settings.jenkins_username is None:
            raise JenkinsConfigurationError("Set SHCICD_JENKINS_USERNAME in local .env")
        if settings.jenkins_token is None:
            raise JenkinsConfigurationError("Set SHCICD_JENKINS_TOKEN in local .env")

        self._base_url = settings.jenkins_url.rstrip("/")
        self._auth = (settings.jenkins_username, settings.jenkins_token.get_secret_value())
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=10.0)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        if self._owns_client:
            self._client.close()

    def get_jobs(self) -> list[JenkinsJob]:
        try:
            response = self._client.get(
                f"{self._base_url}/api/json",
                params={"tree": "jobs[name,color]"},
                auth=self._auth,
            )
        except httpx.RequestError as exc:
            raise JenkinsAdapterError("Jenkins API request failed") from exc

        if response.status_code in {401, 403}:
            raise JenkinsAuthenticationError(
                "Jenkins rejected the credentials or they lack Hudson.Read permission"
            )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise JenkinsAdapterError(
                f"Jenkins API returned HTTP {response.status_code}"
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise JenkinsAdapterError("Jenkins API returned invalid JSON") from exc

        if not isinstance(payload, Mapping) or not isinstance(payload.get("jobs"), list):
            raise JenkinsAdapterError("Jenkins API response is missing the jobs list")

        jobs: list[JenkinsJob] = []
        for item in payload["jobs"]:
            if not isinstance(item, Mapping):
                raise JenkinsAdapterError("Jenkins API returned an invalid job record")
            name = item.get("name")
            color = item.get("color")
            if not isinstance(name, str) or (color is not None and not isinstance(color, str)):
                raise JenkinsAdapterError("Jenkins API returned an invalid job name or status")
            jobs.append(JenkinsJob(name=name, color=color))
        return jobs
    def get_latest_build(self, job_name: str) -> dict[str, object] | None:
        if not job_name or "/" in job_name:
            raise JenkinsAdapterError("Expected a top-level Jenkins job name")
        try:
            response = self._client.get(
                f"{self._base_url}/job/{quote(job_name, safe='')}/api/json",
                params={"tree": "lastBuild[number,result,building]"},
                auth=self._auth,
            )
            if response.status_code in {401, 403}:
                raise JenkinsAuthenticationError("Jenkins denied read access")
            response.raise_for_status()
            payload = response.json()
        except httpx.RequestError as exc:
            raise JenkinsAdapterError("Jenkins API request failed") from exc
        except httpx.HTTPStatusError as exc:
            raise JenkinsAdapterError(f"Jenkins API returned HTTP {response.status_code}") from exc
        except ValueError as exc:
            raise JenkinsAdapterError("Jenkins API returned invalid JSON") from exc

        if not isinstance(payload, dict) or "lastBuild" not in payload:
            raise JenkinsAdapterError("Jenkins response is missing lastBuild")
        build = payload["lastBuild"]
        if build is None:
            return None
        if (
            not isinstance(build, dict)
            or type(build.get("number")) is not int
            or type(build.get("building")) is not bool
            or "result" not in build
            or (build.get("result") is not None and not isinstance(build.get("result"), str))
        ):
            raise JenkinsAdapterError("Jenkins returned invalid build data")
        return {
            "number": build["number"],
            "result": build["result"],
            "building": build["building"],
        }