import httpx
import pytest

from self_healing_cicd.adapters.github import FailedRun, GitHubAdapter, GitHubAdapterError
from self_healing_cicd.settings import Settings


def github_settings() -> Settings:
    return Settings(_env_file=None, github_repo="example/project", github_token=None)


def test_reads_failed_runs() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/repos/example/project/actions/runs"
        assert request.url.params["status"] == "failure"
        return httpx.Response(200, json={"workflow_runs": [{
            "id": 123,
            "name": "CI",
            "conclusion": "failure",
            "html_url": "https://github.com/example/project/actions/runs/123",
        }]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = GitHubAdapter(github_settings(), client=client)
        assert adapter.get_recent_failed_runs() == [FailedRun(
            id=123,
            name="CI",
            conclusion="failure",
            url="https://github.com/example/project/actions/runs/123",
        )]


def test_missing_runs_is_an_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = GitHubAdapter(github_settings(), client=client)
        with pytest.raises(GitHubAdapterError, match="missing workflow_runs"):
            adapter.get_recent_failed_runs()


def test_api_error_is_not_treated_as_no_failures() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = GitHubAdapter(github_settings(), client=client)
        with pytest.raises(GitHubAdapterError, match="HTTP 403"):
            adapter.get_recent_failed_runs()