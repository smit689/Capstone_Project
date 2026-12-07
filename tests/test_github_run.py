import httpx
import pytest

from self_healing_cicd.adapters.github import GitHubAdapter, GitHubAdapterError, GitHubRun
from self_healing_cicd.settings import Settings


def settings() -> Settings:
    return Settings(_env_file=None, github_repo="example/project", github_token=None)


def test_get_run_reads_live_fields() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/repos/example/project/actions/runs/123"
        return httpx.Response(200, json={
            "id": 123,
            "status": "completed",
            "conclusion": "failure",
            "run_attempt": 2,
            "head_sha": "a" * 40,
        })

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = GitHubAdapter(settings(), client=client)
        assert adapter.get_run(123) == GitHubRun(123, "completed", "failure", 2, "a" * 40)


@pytest.mark.parametrize(
    ("field", "value"),
    [("id", 124), ("run_attempt", 0), ("head_sha", "invalid"), ("conclusion", ["failure"])],
)
def test_invalid_run_details_are_rejected(field, value) -> None:
    payload = {
        "id": 123,
        "status": "completed",
        "conclusion": "failure",
        "run_attempt": 1,
        "head_sha": "a" * 40,
    }
    payload[field] = value

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = GitHubAdapter(settings(), client=client)
        with pytest.raises(GitHubAdapterError, match="invalid run details"):
            adapter.get_run(123)