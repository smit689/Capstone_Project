import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from self_healing_cicd.attempts import AttemptStore
from self_healing_cicd.audit import AuditLog
from self_healing_cicd.incident_store import IncidentStore
from self_healing_cicd.incidents import Incident
from self_healing_cicd.proposal import Proposal
from self_healing_cicd.runbook import load_runbook
from self_healing_cicd.workflow import process_proposal

RUNBOOK_PATH = Path(__file__).resolve().parents[1] / "config" / "runbook.yaml"


def proposal(action: str = "rerun_github_flaky_test") -> Proposal:
    return Proposal(
        action=action,
        root_cause="Fictional cause",
        evidence=["Fictional evidence"],
        explanation="Fictional rationale",
        confidence=0.8,
    )


def setup_stores(tmp_path: Path):
    database = tmp_path / "workflow.sqlite3"
    runbook = load_runbook(RUNBOOK_PATH)
    incident = Incident("github_actions", "123", "Fictional failed workflow")
    checkers = {
        name: (lambda: True)
        for name in runbook.actions["rerun_github_flaky_test"].preconditions
    }
    return (
        runbook,
        incident,
        AuditLog(database),
        IncidentStore(database),
        AttemptStore(database),
        checkers,
    )


def test_dry_run_releases_claim_then_successful_action_is_validated(tmp_path: Path) -> None:
    runbook, incident, audit, incidents, attempts, checkers = setup_stores(tmp_path)
    calls = []
    executors = {"rerun_github_flaky_test": lambda item: calls.append(item.external_id)}
    validators = {"rerun_github_flaky_test": lambda item: True}

    dry_run = process_proposal(
        runbook,
        incident,
        proposal(),
        audit=audit,
        incidents=incidents,
        attempts=attempts,
        precondition_checkers=checkers,
        executors=executors,
        validators=validators,
    )
    result = process_proposal(
        runbook,
        incident,
        proposal(),
        audit=audit,
        incidents=incidents,
        attempts=attempts,
        precondition_checkers=checkers,
        executors=executors,
        validators=validators,
        execution_enabled=True,
    )

    assert dry_run.status == "dry_run"
    assert dry_run.decision is not None and dry_run.decision.reason == "dry_run"
    assert result.status == "resolved"
    assert result.attempt == 1
    assert calls == ["123"]
    assert incidents.get_status("github_actions:123") == "resolved"
    with closing(sqlite3.connect(audit.path)) as connection:
        events = connection.execute(
            "SELECT event FROM execution_events ORDER BY id"
        ).fetchall()
    assert events == [("started",), ("succeeded",)]


def test_missing_approval_blocks_executor_and_finishes_incident(tmp_path: Path) -> None:
    runbook, incident, audit, incidents, attempts, _checkers = setup_stores(tmp_path)
    calls = []

    result = process_proposal(
        runbook,
        incident,
        proposal("rollback_argo_deployment"),
        audit=audit,
        incidents=incidents,
        attempts=attempts,
        precondition_checkers={
            name: (lambda: True)
            for name in runbook.actions["rollback_argo_deployment"].preconditions
        },
        executors={"rollback_argo_deployment": lambda item: calls.append(item)},
        validators={"rollback_argo_deployment": lambda item: True},
        execution_enabled=True,
    )

    assert result.status == "escalated"
    assert result.decision is not None
    assert result.decision.reason == "human_approval_required"
    assert calls == []
    assert incidents.get_status("github_actions:123") == "escalated"


def test_failed_post_action_validation_escalates_and_is_not_retried(tmp_path: Path) -> None:
    runbook, incident, audit, incidents, attempts, checkers = setup_stores(tmp_path)
    calls = []

    result = process_proposal(
        runbook,
        incident,
        proposal(),
        audit=audit,
        incidents=incidents,
        attempts=attempts,
        precondition_checkers=checkers,
        executors={"rerun_github_flaky_test": lambda item: calls.append(item.external_id)},
        validators={"rerun_github_flaky_test": lambda item: False},
        execution_enabled=True,
    )

    assert result.status == "escalated"
    assert result.attempt == 1
    assert calls == ["123"]
    assert incidents.get_status("github_actions:123") == "escalated"
    assert attempts.get_attempts("github_actions:123", "rerun_github_flaky_test") == 1
    assert process_proposal(
        runbook,
        incident,
        proposal(),
        audit=audit,
        incidents=incidents,
        attempts=attempts,
        precondition_checkers=checkers,
        executors={},
        validators={},
        execution_enabled=True,
    ).status == "duplicate"


def test_executor_failure_is_audited_and_escalated(tmp_path: Path) -> None:
    runbook, incident, audit, incidents, attempts, checkers = setup_stores(tmp_path)

    def fail(item):
        raise RuntimeError("fictional executor failure")

    with pytest.raises(RuntimeError, match="fictional executor failure"):
        process_proposal(
            runbook,
            incident,
            proposal(),
            audit=audit,
            incidents=incidents,
            attempts=attempts,
            precondition_checkers=checkers,
            executors={"rerun_github_flaky_test": fail},
            validators={"rerun_github_flaky_test": lambda item: True},
            execution_enabled=True,
        )

    assert incidents.get_status("github_actions:123") == "escalated"
    with closing(sqlite3.connect(audit.path)) as connection:
        events = connection.execute(
            "SELECT event FROM execution_events ORDER BY id"
        ).fetchall()
    assert events == [("started",), ("failed",)]


def test_executor_and_validator_must_be_provided_before_any_action(tmp_path: Path) -> None:
    runbook, incident, audit, incidents, attempts, checkers = setup_stores(tmp_path)
    calls = []

    result = process_proposal(
        runbook,
        incident,
        proposal(),
        audit=audit,
        incidents=incidents,
        attempts=attempts,
        precondition_checkers=checkers,
        executors={},
        validators={},
        execution_enabled=True,
    )

    assert result.status == "escalated"
    assert result.decision is not None and result.decision.reason == "executor_unavailable"
    assert calls == []
    assert incidents.get_status("github_actions:123") == "escalated"
