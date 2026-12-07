from unittest.mock import Mock

import pytest

from self_healing_cicd.adapters.github import GitHubAdapter, GitHubAdapterError
from self_healing_cicd.policy import PreconditionUnavailable
from self_healing_cicd.preconditions import github_changed_paths_are_documentation


@pytest.mark.parametrize(
    ("paths", "expected"),
    [
        (["README.md", "docs/guide.md", "docs/setup.rst"], True),
        ([], False),
        (["README.md", "src/service.py"], False),
        (["docs/new.md", "src/old.py"], False),
        (["docs/../src/service.md"], False),
        (["docs\\guide.md"], False),
        ([".github/workflows/ci.yml"], False),
    ],
)
def test_only_documentation_paths_are_accepted(paths, expected) -> None:
    adapter = Mock(spec=GitHubAdapter)
    adapter.get_changed_paths.return_value = paths

    assert github_changed_paths_are_documentation(adapter, "a" * 40) is expected


def test_unavailable_commit_lookup_fails_closed() -> None:
    adapter = Mock(spec=GitHubAdapter)
    adapter.get_changed_paths.side_effect = GitHubAdapterError("unavailable")

    with pytest.raises(PreconditionUnavailable):
        github_changed_paths_are_documentation(adapter, "a" * 40)