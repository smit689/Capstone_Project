import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from self_healing_cicd.audit import AuditLog
from self_healing_cicd.policy import PolicyDecision


def test_decision_is_persisted(tmp_path: Path) -> None:
    path = tmp_path / "audit.sqlite3"
    audit = AuditLog(path)
    audit.record_decision(
        "github:123", "rerun_github_flaky_test", PolicyDecision(False, "dry_run")
    )

    with closing(sqlite3.connect(path)) as connection:
        row = connection.execute(
            "SELECT incident_id, action_id, allowed, reason FROM policy_decisions"
        ).fetchone()

    assert row == ("github:123", "rerun_github_flaky_test", 0, "dry_run")


def test_invalid_identifier_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "audit.sqlite3"
    audit = AuditLog(path)

    with pytest.raises(ValueError, match="Invalid incident identifier"):
        audit.record_decision(
            "raw log with spaces", "rerun_github_flaky_test", PolicyDecision(False, "dry_run")
        )

    with closing(sqlite3.connect(path)) as connection:
        count = connection.execute("SELECT COUNT(*) FROM policy_decisions").fetchone()[0]
    assert count == 0