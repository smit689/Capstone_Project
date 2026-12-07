from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

from self_healing_cicd.settings import Settings


class GitHubAdapterError(RuntimeError):
    pass


@dataclass(frozen=True)
class FailedRun:
    id: int
    name: str
    conclusion: str
    url: str


@dataclass(frozen=True)
class GitHubRun:
    id: int
    status: str
    conclusion: str | None
    attempt: int
    head_sha: str


class GitHubAdapter:
    def __init__(self, settings: Settings, *, client: httpx.Client | None = None) -> None:
        repo = settings.github_repo
        if not repo or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            raise GitHubAdapterError("Set SHCICD_GITHUB_REPO to owner/repository")
        if any(part in {".", ".."} for part in repo.split("/")):
            raise GitHubAdapterError("Invalid repository name")
        self._repo = repo
        self._headers = {"Accept": "application/vnd.github+json"}
        if settings.github_token is not None:
            self._headers["Authorization"] = f"Bearer {settings.github_token.get_secret_value()}"
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=10.0)

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def get_recent_failed_runs(self) -> list[FailedRun]:
        try:
            response = self._client.get(
                f"https://api.github.com/repos/{self._repo}/actions/runs",
                params={"status": "failure", "per_page": 20},
                headers=self._headers,
            )
            response.raise_for_status()
            payload = response.json()
        except httpx.RequestError as exc:
            raise GitHubAdapterError("GitHub API request failed") from exc
        except httpx.HTTPStatusError as exc:
            raise GitHubAdapterError(f"GitHub API returned HTTP {response.status_code}") from exc
        except ValueError as exc:
            raise GitHubAdapterError("GitHub API returned invalid JSON") from exc

        if not isinstance(payload, dict) or not isinstance(payload.get("workflow_runs"), list):
            raise GitHubAdapterError("GitHub response is missing workflow_runs")
        runs: list[FailedRun] = []
        for item in payload["workflow_runs"]:
            if (
                not isinstance(item, dict)
                or type(item.get("id")) is not int
                or not isinstance(item.get("name"), str)
                or item.get("conclusion") != "failure"
                or not isinstance(item.get("html_url"), str)
            ):
                raise GitHubAdapterError("GitHub returned invalid failed-run data")
            runs.append(
                FailedRun(
                    id=item["id"],
                    name=item["name"],
                    conclusion=item["conclusion"],
                    url=item["html_url"],
                )
            )
        return runs

    def get_run(self, run_id: int) -> GitHubRun:
        if type(run_id) is not int or run_id < 1:
            raise GitHubAdapterError("Run ID must be a positive integer")
        try:
            response = self._client.get(
                f"https://api.github.com/repos/{self._repo}/actions/runs/{run_id}",
                headers=self._headers,
            )
            response.raise_for_status()
            payload = response.json()
        except httpx.RequestError as exc:
            raise GitHubAdapterError("GitHub API request failed") from exc
        except httpx.HTTPStatusError as exc:
            raise GitHubAdapterError(f"GitHub API returned HTTP {response.status_code}") from exc
        except ValueError as exc:
            raise GitHubAdapterError("GitHub API returned invalid JSON") from exc

        if (
            not isinstance(payload, dict)
            or type(payload.get("id")) is not int
            or payload["id"] != run_id
            or not isinstance(payload.get("status"), str)
            or "conclusion" not in payload
            or (payload["conclusion"] is not None and not isinstance(payload["conclusion"], str))
            or type(payload.get("run_attempt")) is not int
            or payload["run_attempt"] < 1
            or not isinstance(payload.get("head_sha"), str)
            or not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", payload["head_sha"])
        ):
            raise GitHubAdapterError("GitHub returned invalid run details")
        return GitHubRun(
            id=payload["id"],
            status=payload["status"],
            conclusion=payload["conclusion"],
            attempt=payload["run_attempt"],
            head_sha=payload["head_sha"],
        )

    def _request(self, method: str, path: str, *, json: dict | None = None) -> httpx.Response:
        try:
            response = self._client.request(
                method, f"https://api.github.com/repos/{self._repo}{path}",
                headers=self._headers, json=json,
            )
            response.raise_for_status()
            return response
        except httpx.RequestError as exc:
            raise GitHubAdapterError("GitHub API request failed") from exc
        except httpx.HTTPStatusError as exc:
            raise GitHubAdapterError(f"GitHub API returned HTTP {exc.response.status_code}") from exc

    def rerun_failed_jobs(self, run_id: int) -> None:
        if type(run_id) is not int or run_id < 1:
            raise GitHubAdapterError("Run ID must be a positive integer")
        self._request("POST", f"/actions/runs/{run_id}/rerun-failed-jobs")

    def get_commit_author(self, commit_sha: str) -> str | None:
        if not isinstance(commit_sha, str) or not re.fullmatch(
            r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", commit_sha
        ):
            raise GitHubAdapterError("Commit SHA is invalid")
        try:
            payload = self._request("GET", f"/commits/{commit_sha}").json()
        except ValueError as exc:
            raise GitHubAdapterError("GitHub API returned invalid JSON") from exc
        author = payload.get("author") if isinstance(payload, dict) else None
        login = author.get("login") if isinstance(author, dict) else None
        return login if isinstance(login, str) and login else None

    def create_issue(self, title: str, body: str, *, assignee: str | None = None) -> str:
        data: dict = {"title": title[:200], "body": body}
        if assignee:
            data["assignees"] = [assignee]
        try:
            payload = self._request("POST", "/issues", json=data).json()
        except ValueError as exc:
            raise GitHubAdapterError("GitHub API returned invalid JSON") from exc
        url = payload.get("html_url") if isinstance(payload, dict) else None
        if not isinstance(url, str):
            raise GitHubAdapterError("GitHub returned invalid issue data")
        return url

    def get_changed_paths(self, commit_sha: str) -> list[str]:
        if not isinstance(commit_sha, str) or not re.fullmatch(
            r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", commit_sha
        ):
            raise GitHubAdapterError("Commit SHA is invalid")

        paths: list[str] = []
        for page in range(1, 31):
            try:
                response = self._client.get(
                    f"https://api.github.com/repos/{self._repo}/commits/{commit_sha}",
                    params={"per_page": 100, "page": page},
                    headers=self._headers,
                )
                response.raise_for_status()
                payload = response.json()
            except httpx.RequestError as exc:
                raise GitHubAdapterError("GitHub API request failed") from exc
            except httpx.HTTPStatusError as exc:
                raise GitHubAdapterError(
                    f"GitHub API returned HTTP {response.status_code}"
                ) from exc
            except ValueError as exc:
                raise GitHubAdapterError("GitHub API returned invalid JSON") from exc

            if (
                not isinstance(payload, dict)
                or not isinstance(payload.get("sha"), str)
                or payload["sha"].lower() != commit_sha.lower()
                or not isinstance(payload.get("files"), list)
            ):
                raise GitHubAdapterError("GitHub returned invalid commit details")
            for item in payload["files"]:
                if (
                    not isinstance(item, dict)
                    or not isinstance(item.get("filename"), str)
                    or not item["filename"]
                    or not isinstance(item.get("status"), str)
                    or item.get("status") not in {"added", "modified", "removed", "renamed"}
                ):
                    raise GitHubAdapterError("GitHub returned invalid changed-file data")
                paths.append(item["filename"])
                if item["status"] == "renamed":
                    previous = item.get("previous_filename")
                    if not isinstance(previous, str) or not previous:
                        raise GitHubAdapterError("GitHub omitted the original renamed path")
                    paths.append(previous)
            if len(paths) >= 3000:
                raise GitHubAdapterError("Commit file list may be truncated")
            if "next" not in response.links:
                return paths
        raise GitHubAdapterError("Commit file pagination exceeded the safety limit")