import sqlite3
from contextlib import closing
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from self_healing_cicd import cli, offline_demo
from self_healing_cicd.incident_store import IncidentStore
from self_healing_cicd.proposal import ProposalError
from self_healing_cicd.runbook import load_runbook

RUNBOOK_PATH = Path(__file__).resolve().parents[1] / "config" / "runbook.yaml"


def test_offline_demo_records_safe_decisions_without_network(tmp_path, monkeypatch) -> None:
    def forbid_network(*args, **kwargs):
        raise AssertionError("offline demo must not use the network")

    monkeypatch.setattr(httpx.Client, "send", forbid_network)
    audit_path = tmp_path / "demo.sqlite3"
    result = CliRunner().invoke(
        cli.app,
        ["offline-demo", "--runbook-path", str(RUNBOOK_PATH), "--audit-path", str(audit_path)],
    )

    assert result.exit_code == 0, result.output
    assert "fictional evidence; no AI or live system calls/actions" in result.output
    assert "Offline-only simulated action: validation passed" in result.output
    assert "Dry-run policy: dry_run" in result.output
    assert "Execution-mode policy: authorized" in result.output
    assert "fictional, not live" in result.output
    assert result.output.count("Fictional workflow outcome: resolved") == 3
    assert "Jenkins flaky test: Fictional flaky Jenkins build" in result.output
    assert "Airflow recovered task: Fictional task failed after upstream recovery" in result.output
    assert "precondition_failed:changes_are_documentation_only" in result.output
    assert "human_approval_required" in result.output
    assert result.output.count("precondition_failed:root_cause_incident_is_resolved") == 4
    with closing(sqlite3.connect(audit_path)) as connection:
        rows = connection.execute(
            "SELECT incident_id, allowed, reason FROM policy_decisions ORDER BY id"
        ).fetchall()
        execution_events = connection.execute(
            "SELECT event FROM execution_events ORDER BY id"
        ).fetchall()
    assert rows == [
        ("github_actions:101", 0, "dry_run"),
        ("github_actions:101", 1, "authorized"),
        ("github_actions:102", 0, "precondition_failed:changes_are_documentation_only"),
        ("argo_cd:demo:103", 0, "human_approval_required"),
        ("jenkins:demo:104", 0, "precondition_failed:root_cause_incident_is_resolved"),
        ("airflow:demo:105", 0, "precondition_failed:root_cause_incident_is_resolved"),
        ("jenkins:demo:106", 0, "dry_run"),
        ("jenkins:demo:106", 1, "authorized"),
        ("airflow:demo:107", 0, "dry_run"),
        ("airflow:demo:107", 1, "authorized"),
    ]
    assert execution_events == [
        ("started",),
        ("succeeded",),
        ("started",),
        ("succeeded",),
        ("started",),
        ("succeeded",),
    ]
    repeated = CliRunner().invoke(
        cli.app,
        ["offline-demo", "--runbook-path", str(RUNBOOK_PATH), "--audit-path", str(audit_path)],
    )
    assert repeated.exit_code == 0, repeated.output
    assert "No new fictional incidents; all scenarios were already recorded." in repeated.output
    with closing(sqlite3.connect(audit_path)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM policy_decisions").fetchone()[0] == 10
    incidents = IncidentStore(audit_path)
    assert incidents.get_status("github_actions:101") == "resolved"
    assert incidents.get_status("github_actions:102") == "escalated"
    assert incidents.get_status("jenkins:demo:106") == "resolved"
    assert incidents.get_status("airflow:demo:107") == "resolved"


def test_offline_demo_reports_invalid_runbook(tmp_path) -> None:
    result = CliRunner().invoke(
        cli.app,
        [
            "offline-demo",
            "--runbook-path",
            str(tmp_path / "missing.yaml"),
            "--audit-path",
            str(tmp_path / "demo.sqlite3"),
        ],
    )
    assert result.exit_code == 1
    assert "Offline demo failed: Cannot read runbook" in result.output
    assert not (tmp_path / "demo.sqlite3").exists()


def test_offline_demo_releases_claim_when_proposal_validation_fails(
    tmp_path, monkeypatch
) -> None:
    audit_path = tmp_path / "demo.sqlite3"

    def invalid_proposal(*args, **kwargs):
        raise ProposalError("invalid fictional response")

    monkeypatch.setattr(offline_demo, "parse_proposal", invalid_proposal)
    with pytest.raises(ProposalError, match="invalid fictional response"):
        offline_demo.run_offline_demo(load_runbook(RUNBOOK_PATH), audit_path)

    assert IncidentStore(audit_path).get_status("github_actions:101") is None
    monkeypatch.undo()
    assert len(offline_demo.run_offline_demo(load_runbook(RUNBOOK_PATH), audit_path)) == 7


def test_audit_report_summarizes_local_decisions_actions_and_outcomes(tmp_path) -> None:
    audit_path = tmp_path / "demo.sqlite3"
    demo = CliRunner().invoke(
        cli.app,
        ["offline-demo", "--runbook-path", str(RUNBOOK_PATH), "--audit-path", str(audit_path)],
    )
    assert demo.exit_code == 0, demo.output

    report = CliRunner().invoke(cli.app, ["audit-report", "--audit-path", str(audit_path)])

    assert report.exit_code == 0, report.output
    assert "not evidence of live execution or recovery" in report.output
    assert "Recorded decisions: 10" in report.output
    assert "Authorized: 3" in report.output
    assert "Denied: 7" in report.output
    assert "Recorded action events: 6 (started=3, succeeded=3, failed=0)" in report.output
    assert "Fictional incident outcomes: resolved=3, escalated=4, in_progress=0" in report.output
