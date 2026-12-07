from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from self_healing_cicd.adapters.github import FailedRun
from self_healing_cicd.attempts import AttemptStore
from self_healing_cicd.audit import AuditLog
from self_healing_cicd.incident_store import IncidentStore
from self_healing_cicd.incidents import Incident, github_incidents
from self_healing_cicd.policy import PolicyDecision
from self_healing_cicd.proposal import Proposal, parse_proposal
from self_healing_cicd.runbook import Runbook
from self_healing_cicd.workflow import process_proposal


@dataclass(frozen=True)
class DemoResult:
    scenario: str
    incident: Incident
    proposal: Proposal
    dry_run_decision: PolicyDecision
    decision: PolicyDecision
    workflow_status: str
    simulated_validation: bool | None


def _simulate_action(action_id: str) -> bool:
    """Return a fixed fictional result for the offline-only demonstration."""
    if action_id not in {
        "rerun_github_flaky_test",
        "rebuild_jenkins_after_flaky_test",
        "clear_airflow_task_after_recovery",
    }:
        raise ValueError("No offline simulation is defined for this action")
    return True


def run_offline_demo(runbook: Runbook, audit_path: Path) -> list[DemoResult]:
    """Run fixed fictional examples; never connect to a model or live system."""
    github_runs = [
        FailedRun(101, "fictional flaky test", "failure", ""),
        FailedRun(102, "fictional code defect", "failure", ""),
    ]
    flaky, defect = github_incidents(github_runs)
    examples = [
        (
            "Flaky test",
            flaky,
            "rerun_github_flaky_test",
            "A fictional documentation-only change may have a flaky test.",
            {
                "run_is_failed": True,
                "attempt_below_limit": True,
                "changes_are_documentation_only": True,
                "failure_signature_is_known_flaky": True,
            },
        ),
        (
            "Code defect",
            defect,
            "rerun_github_flaky_test",
            "A fictional code change must not be retried as a documentation-only change.",
            {
                "run_is_failed": True,
                "attempt_below_limit": True,
                "changes_are_documentation_only": False,
                "failure_signature_is_known_flaky": False,
            },
        ),
        (
            "Unhealthy deployment",
            Incident("argo_cd", "demo:103", "Fictional unhealthy deployment"),
            "rollback_argo_deployment",
            "A fictional deployment may need a rollback, subject to approval.",
            {
                "deployment_is_unhealthy": True,
                "target_revision_is_last_known_good": True,
            },
        ),
        (
            "Blocked Jenkins follow-up",
            Incident("jenkins", "demo:104", "Fictional downstream smoke-test failure"),
            "rebuild_jenkins_after_recovery",
            "A fictional downstream failure must wait until its unhealthy dependency recovers.",
            {
                "root_cause_incident_is_resolved": False,
                "upstream_dependencies_are_healthy": False,
                "build_failed_due_to_dependent_service": True,
            },
        ),
        (
            "Blocked Airflow follow-up",
            Incident("airflow", "demo:105", "Fictional downstream data-task failure"),
            "clear_airflow_task_after_recovery",
            "A fictional data task must wait until its upstream service recovers.",
            {
                "root_cause_incident_is_resolved": False,
                "upstream_service_is_healthy": False,
                "task_is_failed": True,
            },
        ),
        (
            "Jenkins flaky test",
            Incident("jenkins", "demo:106", "Fictional flaky Jenkins build"),
            "rebuild_jenkins_after_flaky_test",
            "A fictional known-flaky test may be rebuilt after documentation-only changes.",
            {
                "build_is_failed": True,
                "attempt_below_limit": True,
                "changes_are_documentation_only": True,
                "failure_signature_is_known_flaky": True,
            },
        ),
        (
            "Airflow recovered task",
            Incident("airflow", "demo:107", "Fictional task failed after upstream recovery"),
            "clear_airflow_task_after_recovery",
            "A fictional failed task may be cleared after its upstream dependency recovers.",
            {
                "root_cause_incident_is_resolved": True,
                "upstream_service_is_healthy": True,
                "task_is_failed": True,
            },
        ),
    ]
    audit = AuditLog(audit_path)
    incidents = IncidentStore(audit_path)
    attempts = AttemptStore(audit_path)
    simulated_scenarios = {
        "Flaky test",
        "Jenkins flaky test",
        "Airflow recovered task",
    }
    results = []
    for scenario, incident, action, explanation, conditions in examples:
        proposal = parse_proposal(
            json.dumps(
                {
                    "action": action,
                    "root_cause": "Fictional root cause for demonstration only.",
                    "evidence": ["Fictional evidence created for the offline demo."],
                    "explanation": explanation,
                    "confidence": 0.75,
                }
            ),
            runbook,
        )
        checkers = {
            name: (lambda value=value: value) for name, value in conditions.items()
        }
        dry_run = process_proposal(
            runbook,
            incident,
            proposal,
            audit=audit,
            incidents=incidents,
            attempts=attempts,
            precondition_checkers=checkers,
            executors={},
            validators={},
        )
        if dry_run.status == "duplicate":
            continue
        dry_run_decision = dry_run.decision or PolicyDecision(False, "duplicate")
        decision = dry_run_decision
        workflow_status = dry_run.status
        simulated_validation = None
        if scenario in simulated_scenarios and dry_run.status == "dry_run":
            execution = process_proposal(
                runbook,
                incident,
                proposal,
                audit=audit,
                incidents=incidents,
                attempts=attempts,
                precondition_checkers=checkers,
                executors={proposal.action: lambda _: None},
                validators={
                    proposal.action: lambda _, action_id=proposal.action: _simulate_action(
                        action_id
                    )
                },
                execution_enabled=True,
            )
            decision = execution.decision or PolicyDecision(False, execution.status)
            workflow_status = execution.status
            simulated_validation = execution.status == "resolved"
        results.append(
            DemoResult(
                scenario,
                incident,
                proposal,
                dry_run_decision,
                decision,
                workflow_status,
                simulated_validation,
            )
        )
    return results
