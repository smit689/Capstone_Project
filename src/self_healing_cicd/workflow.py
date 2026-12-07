from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from self_healing_cicd.attempts import AttemptStore
from self_healing_cicd.audit import AuditLog
from self_healing_cicd.guard import authorize_and_audit
from self_healing_cicd.incident_store import IncidentStore
from self_healing_cicd.incidents import Incident
from self_healing_cicd.policy import PolicyDecision
from self_healing_cicd.proposal import Proposal
from self_healing_cicd.runbook import Runbook

PreconditionCheckers = Mapping[str, Callable[[], bool]]
ActionHandlers = Mapping[str, Callable[[Incident], None]]
ActionValidators = Mapping[str, Callable[[Incident], bool]]


@dataclass(frozen=True)
class WorkflowResult:
    status: str
    decision: PolicyDecision | None
    attempt: int | None = None


def process_proposal(
    runbook: Runbook,
    incident: Incident,
    proposal: Proposal,
    *,
    audit: AuditLog,
    incidents: IncidentStore,
    attempts: AttemptStore,
    precondition_checkers: PreconditionCheckers,
    executors: ActionHandlers,
    validators: ActionValidators,
    execution_enabled: bool = False,
    human_approved: bool = False,
) -> WorkflowResult:
    """Apply a proposal through policy, bounded execution, validation, and deduplication."""
    incident_id = f"{incident.source}:{incident.external_id}"
    if not incidents.claim(incident_id):
        return WorkflowResult("duplicate", None)
    try:
        return _process_claimed(
            runbook,
            incident,
            proposal,
            incident_id=incident_id,
            audit=audit,
            incidents=incidents,
            attempts=attempts,
            precondition_checkers=precondition_checkers,
            executors=executors,
            validators=validators,
            execution_enabled=execution_enabled,
            human_approved=human_approved,
        )
    except Exception:
        incidents.release(incident_id)
        raise


def _process_claimed(
    runbook: Runbook,
    incident: Incident,
    proposal: Proposal,
    *,
    incident_id: str,
    audit: AuditLog,
    incidents: IncidentStore,
    attempts: AttemptStore,
    precondition_checkers: PreconditionCheckers,
    executors: ActionHandlers,
    validators: ActionValidators,
    execution_enabled: bool,
    human_approved: bool,
) -> WorkflowResult:
    action_id = proposal.action
    if action_id == "escalate":
        decision = PolicyDecision(False, "model_requested_escalation")
        audit.record_decision(incident_id, action_id, decision)
        incidents.finish(incident_id, "escalated")
        return WorkflowResult("escalated", decision)

    rule = runbook.actions.get(action_id)
    if rule is None:
        decision = PolicyDecision(False, "action_not_allowlisted")
        audit.record_decision(incident_id, action_id, decision)
        incidents.finish(incident_id, "escalated")
        return WorkflowResult("escalated", decision)

    prior_attempts = attempts.get_attempts(incident_id, action_id)
    decision = authorize_and_audit(
        runbook,
        audit,
        incident_id,
        action_id,
        prior_attempts=prior_attempts,
        precondition_checkers=precondition_checkers,
        execution_enabled=execution_enabled,
        human_approved=human_approved,
    )
    if not decision.allowed:
        if decision.reason == "dry_run":
            incidents.release(incident_id)
            return WorkflowResult("dry_run", decision)
        incidents.finish(incident_id, "escalated")
        return WorkflowResult("escalated", decision)

    executor = executors.get(action_id)
    validator = validators.get(action_id)
    if executor is None or validator is None:
        unavailable = PolicyDecision(False, "executor_unavailable")
        audit.record_decision(incident_id, action_id, unavailable)
        incidents.finish(incident_id, "escalated")
        return WorkflowResult("escalated", unavailable)

    attempt = attempts.reserve(incident_id, action_id, rule.max_attempts)
    if attempt is None:
        exhausted = PolicyDecision(False, "attempt_limit_reached")
        audit.record_decision(incident_id, action_id, exhausted)
        incidents.finish(incident_id, "escalated")
        return WorkflowResult("escalated", exhausted)

    audit.record_execution_event(incident_id, action_id, "started")
    try:
        executor(incident)
    except Exception:
        try:
            audit.record_execution_event(incident_id, action_id, "failed")
        finally:
            incidents.finish(incident_id, "escalated")
        raise

    try:
        validated = validator(incident)
    except Exception:
        try:
            audit.record_execution_event(incident_id, action_id, "validation_failed")
        finally:
            incidents.finish(incident_id, "escalated")
        raise
    if type(validated) is not bool:
        try:
            audit.record_execution_event(incident_id, action_id, "validation_failed")
        finally:
            incidents.finish(incident_id, "escalated")
        raise ValueError("Action validator must return a boolean")
    if not validated:
        try:
            audit.record_execution_event(incident_id, action_id, "validation_failed")
        finally:
            incidents.finish(incident_id, "escalated")
        return WorkflowResult("escalated", decision, attempt)

    try:
        audit.record_execution_event(incident_id, action_id, "succeeded")
    except Exception:
        incidents.finish(incident_id, "escalated")
        raise
    incidents.finish(incident_id, "resolved")
    return WorkflowResult("resolved", decision, attempt)
