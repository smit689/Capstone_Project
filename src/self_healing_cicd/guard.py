from __future__ import annotations

from collections.abc import Callable, Mapping

from self_healing_cicd.audit import AuditLog
from self_healing_cicd.policy import PolicyDecision, authorize_action
from self_healing_cicd.runbook import Runbook


def authorize_and_audit(
    runbook: Runbook,
    audit: AuditLog,
    incident_id: str,
    action_id: str,
    *,
    prior_attempts: int,
    precondition_checkers: Mapping[str, Callable[[], bool]],
    execution_enabled: bool = False,
    human_approved: bool = False,
) -> PolicyDecision:
    decision = authorize_action(
        runbook,
        action_id,
        prior_attempts=prior_attempts,
        precondition_checkers=precondition_checkers,
        execution_enabled=execution_enabled,
        human_approved=human_approved,
    )
    audit.record_decision(incident_id, action_id, decision)
    return decision