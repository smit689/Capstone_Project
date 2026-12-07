from __future__ import annotations

import re

from self_healing_cicd.adapters.github import GitHubAdapter, GitHubAdapterError
from self_healing_cicd.adapters.jenkins import JenkinsAdapter, JenkinsAdapterError
from self_healing_cicd.adapters.traffic import TrafficHealthAdapter, TrafficHealthError
from self_healing_cicd.policy import PreconditionUnavailable


def jenkins_build_is_failed(adapter: JenkinsAdapter, job_name: str, build_number: int) -> bool:
    if type(build_number) is not int or build_number < 1:
        raise ValueError("Build number must be a positive integer")
    try:
        build = adapter.get_latest_build(job_name)
    except JenkinsAdapterError as exc:
        raise PreconditionUnavailable("Cannot check Jenkins build state") from exc

    return (
        build is not None
        and build["number"] == build_number
        and build["building"] is False
        and build["result"] == "FAILURE"
    )


def github_run_is_failed(
    adapter: GitHubAdapter, run_id: int, expected_attempt: int, expected_sha: str
) -> bool:
    if type(expected_attempt) is not int or expected_attempt < 1:
        raise ValueError("Expected attempt must be a positive integer")
    if not isinstance(expected_sha, str) or not re.fullmatch(
        r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", expected_sha
    ):
        raise ValueError("Expected commit SHA is invalid")
    try:
        run = adapter.get_run(run_id)
    except GitHubAdapterError as exc:
        raise PreconditionUnavailable("Cannot check GitHub run state") from exc

    return (
        run.status == "completed"
        and run.conclusion == "failure"
        and run.attempt == expected_attempt
        and run.head_sha.lower() == expected_sha.lower()
    )
def is_documentation_path(path: str) -> bool:
    if not isinstance(path, str) or "\\" in path:
        return False
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return False
    if path == "README.md":
        return True
    return (
        len(parts) >= 2
        and parts[0] == "docs"
        and parts[-1].lower().endswith((".md", ".rst"))
    )


def github_changed_paths_are_documentation(adapter: GitHubAdapter, commit_sha: str) -> bool:
    try:
        paths = adapter.get_changed_paths(commit_sha)
    except GitHubAdapterError as exc:
        raise PreconditionUnavailable("Cannot check GitHub changed paths") from exc
    return bool(paths) and all(is_documentation_path(path) for path in paths)
def traffic_service_is_healthy(adapter: TrafficHealthAdapter) -> bool:
    try:
        return adapter.is_healthy()
    except TrafficHealthError as exc:
        raise PreconditionUnavailable("Cannot check traffic service health") from exc