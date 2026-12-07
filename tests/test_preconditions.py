from unittest.mock import Mock

import pytest

from self_healing_cicd.adapters.jenkins import JenkinsAdapter, JenkinsAdapterError
from self_healing_cicd.policy import PreconditionUnavailable
from self_healing_cicd.preconditions import jenkins_build_is_failed


@pytest.mark.parametrize(
    ("build", "expected"),
    [
        ({"number": 1, "building": False, "result": "FAILURE"}, True),
        ({"number": 2, "building": False, "result": "FAILURE"}, False),
        ({"number": 1, "building": False, "result": "SUCCESS"}, False),
        ({"number": 1, "building": True, "result": None}, False),
        (None, False),
    ],
)
def test_jenkins_build_precondition(build, expected) -> None:
    adapter = Mock(spec=JenkinsAdapter)
    adapter.get_latest_build.return_value = build

    assert jenkins_build_is_failed(adapter, "example-job", 1) is expected
    adapter.get_latest_build.assert_called_once_with("example-job")


def test_jenkins_unavailable_fails_closed() -> None:
    adapter = Mock(spec=JenkinsAdapter)
    adapter.get_latest_build.side_effect = JenkinsAdapterError("unavailable")

    with pytest.raises(PreconditionUnavailable):
        jenkins_build_is_failed(adapter, "example-job", 1)