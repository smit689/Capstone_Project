from collections.abc import Callable
from pathlib import Path

import pytest

from self_healing_cicd.policy import (
    PreconditionUnavailable,
    authorize_action,
)
from self_healing_cicd.runbook import Runbook, load_runbook

RUNBOOK_PATH = Path(__file__).resolve().parents[1] / "config" / "runbook.yaml"


@pytest.fixture(scope="module")
def runbook() -> Runbook:
    return load_runbook(RUNBOOK_PATH)


def true_checkers(runbook: Runbook, action_id: str) -> dict[str, Callable[[], bool]]:
    names = runbook.actions[action_id].preconditions
    return {name: lambda: True for name in names}


def test_unknown_action_is_denied(runbook: Runbook) -> None:
    decision = authorize_action(
        runbook,
        "run_arbitrary_command",
        prior_attempts=0,
        precondition_checkers={},
        execution_enabled=True,
    )

    assert decision.allowed is False
    assert decision.reason == "action_not_allowlisted"


def test_missing_precondition_checker_fails_closed(runbook: Runbook) -> None:
    decision = authorize_action(
        runbook,
        "rerun_github_flaky_test",
        prior_attempts=0,
        precondition_checkers={},
        execution_enabled=True,
    )

    assert decision.allowed is False
    assert decision.reason == "precondition_unavailable:run_is_failed"


def test_false_precondition_denies_action(runbook: Runbook) -> None:
    checkers = true_checkers(runbook, "rerun_github_flaky_test")
    checkers["run_is_failed"] = lambda: False

    decision = authorize_action(
        runbook,
        "rerun_github_flaky_test",
        prior_attempts=0,
        precondition_checkers=checkers,
        execution_enabled=True,
    )

    assert decision.allowed is False
    assert decision.reason == "precondition_failed:run_is_failed"


def test_unavailable_live_check_denies_action(runbook: Runbook) -> None:
    checkers = true_checkers(runbook, "rerun_github_flaky_test")

    def unavailable() -> bool:
        raise PreconditionUnavailable("system unavailable")

    checkers["run_is_failed"] = unavailable
    decision = authorize_action(
        runbook,
        "rerun_github_flaky_test",
        prior_attempts=0,
        precondition_checkers=checkers,
        execution_enabled=True,
    )

    assert decision.allowed is False
    assert decision.reason == "precondition_unavailable:run_is_failed"


def test_attempt_limit_denies_action(runbook: Runbook) -> None:
    decision = authorize_action(
        runbook,
        "rerun_github_flaky_test",
        prior_attempts=2,
        precondition_checkers={},
        execution_enabled=True,
    )

    assert decision.allowed is False
    assert decision.reason == "attempt_limit_reached"


def test_medium_risk_action_requires_approval(runbook: Runbook) -> None:
    action_id = "rollback_argo_deployment"
    decision = authorize_action(
        runbook,
        action_id,
        prior_attempts=0,
        precondition_checkers=true_checkers(runbook, action_id),
        execution_enabled=True,
    )

    assert decision.allowed is False
    assert decision.reason == "human_approval_required"


def test_dry_run_never_authorizes_execution(runbook: Runbook) -> None:
    action_id = "rollback_argo_deployment"
    decision = authorize_action(
        runbook,
        action_id,
        prior_attempts=0,
        precondition_checkers=true_checkers(runbook, action_id),
        human_approved=True,
    )

    assert decision.allowed is False
    assert decision.reason == "dry_run"


def test_action_is_allowed_only_after_all_gates_pass(runbook: Runbook) -> None:
    action_id = "rollback_argo_deployment"
    decision = authorize_action(
        runbook,
        action_id,
        prior_attempts=0,
        precondition_checkers=true_checkers(runbook, action_id),
        execution_enabled=True,
        human_approved=True,
    )

    assert decision.allowed is True
    assert decision.reason == "authorized"