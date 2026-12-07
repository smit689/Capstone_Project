from unittest.mock import Mock

import pytest

from self_healing_cicd.adapters.github import GitHubAdapter, GitHubAdapterError, GitHubRun
from self_healing_cicd.policy import PreconditionUnavailable
from self_healing_cicd.preconditions import github_run_is_failed


@pytest.mark.parametrize(
    ("run", "expected"),
    [
        (GitHubRun(123, "completed", "failure", 1, "a" * 40), True),
        (GitHubRun(123, "completed", "failure", 2, "a" * 40), False),
        (GitHubRun(123, "completed", "failure", 1, "b" * 40), False),
        (GitHubRun(123, "completed", "success", 1, "a" * 40), False),
        (GitHubRun(123, "in_progress", None, 1, "a" * 40), False),
    ],
)
def test_run_state_must_match_incident(run, expected) -> None:
    adapter = Mock(spec=GitHubAdapter)
    adapter.get_run.return_value = run

    assert github_run_is_failed(adapter, 123, 1, "a" * 40) is expected
    adapter.get_run.assert_called_once_with(123)


def test_unavailable_github_fails_closed() -> None:
    adapter = Mock(spec=GitHubAdapter)
    adapter.get_run.side_effect = GitHubAdapterError("unavailable")

    with pytest.raises(PreconditionUnavailable):
        github_run_is_failed(adapter, 123, 1, "a" * 40)