import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from self_healing_cicd.audit import AuditLog
from self_healing_cicd.guard import authorize_and_audit
from self_healing_cicd.runbook import load_runbook

RUNBOOK_PATH = Path(__file__).resolve().parents[1] / "config" / "runbook.yaml"
ACTION = "rerun_github_flaky_test"


def test_denial_is_written_to_audit(tmp_path: Path) -> None:
    path = tmp_path / "audit.sqlite3"
    audit = AuditLog(path)
    decision = authorize_and_audit(
        load_runbook(RUNBOOK_PATH), audit, "github:123", ACTION,
        prior_attempts=0, precondition_checkers={},
    )

    assert decision.allowed is False
    with closing(sqlite3.connect(path)) as connection:
        row = connection.execute(
            "SELECT incident_id, allowed, reason FROM policy_decisions"
        ).fetchone()
    assert row == ("github:123", 0, "precondition_unavailable:run_is_failed")


def test_audit_failure_prevents_returning_authorization(tmp_path: Path, monkeypatch) -> None:
    runbook = load_runbook(RUNBOOK_PATH)
    audit = AuditLog(tmp_path / "audit.sqlite3")
    checkers = {name: lambda: True for name in runbook.actions[ACTION].preconditions}

    def fail_write(*args) -> None:
        raise sqlite3.OperationalError("audit unavailable")

    monkeypatch.setattr(audit, "record_decision", fail_write)
    with pytest.raises(sqlite3.OperationalError, match="audit unavailable"):
        authorize_and_audit(
            runbook, audit, "github:123", ACTION,
            prior_attempts=0, precondition_checkers=checkers, execution_enabled=True,
        )