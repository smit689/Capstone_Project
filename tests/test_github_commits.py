import httpx
import pytest

from self_healing_cicd.adapters.github import GitHubAdapter, GitHubAdapterError
from self_healing_cicd.settings import Settings

SHA = "a" * 40


def settings() -> Settings:
    return Settings(_env_file=None, github_repo="example/project", github_token=None)


def test_changed_paths_include_all_pages_and_original_rename() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["per_page"] == "100"
        if request.url.params["page"] == "1":
            return httpx.Response(
                200,
                headers={"Link": '<https://api.github.com/next>; rel="next"'},
                json={"sha": SHA, "files": [{"filename": "README.md", "status": "modified"}]},
            )
        assert request.url.params["page"] == "2"
        return httpx.Response(200, json={"sha": SHA, "files": [{
            "filename": "docs/example.md",
            "previous_filename": "src/example.py",
            "status": "renamed",
        }]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = GitHubAdapter(settings(), client=client)
        assert adapter.get_changed_paths(SHA) == [
            "README.md", "docs/example.md", "src/example.py"
        ]


@pytest.mark.parametrize("item", [
    {"filename": "docs/example.md", "status": "renamed"},
    {"filename": "docs/example.md", "status": ["modified"]},
])
def test_invalid_file_data_is_rejected(item) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"sha": SHA, "files": [item]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = GitHubAdapter(settings(), client=client)
        with pytest.raises(GitHubAdapterError):
            adapter.get_changed_paths(SHA)