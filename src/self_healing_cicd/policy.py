from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from self_healing_cicd.runbook import ApprovalMode, Runbook


class PreconditionUnavailable(Exception):
    """Raised when a required live-state check cannot be completed."""


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str


def authorize_action(
    runbook: Runbook,
    action_id: str,
    *,
    prior_attempts: int,
    precondition_checkers: Mapping[str, Callable[[], bool]],
    execution_enabled: bool = False,
    human_approved: bool = False,
) -> PolicyDecision:
    if prior_attempts < 0:
        return PolicyDecision(False, "invalid_attempt_count")

    rule = runbook.actions.get(action_id)
    if rule is None:
        return PolicyDecision(False, "action_not_allowlisted")

    if prior_attempts >= rule.max_attempts:
        return PolicyDecision(False, "attempt_limit_reached")

    for name in rule.preconditions:
        checker = precondition_checkers.get(name)
        if checker is None:
            return PolicyDecision(False, f"precondition_unavailable:{name}")
        try:
            result = checker()
        except PreconditionUnavailable:
            return PolicyDecision(False, f"precondition_unavailable:{name}")
        if type(result) is not bool:
            return PolicyDecision(False, f"precondition_invalid_result:{name}")
        if not result:
            return PolicyDecision(False, f"precondition_failed:{name}")

    if rule.approval is ApprovalMode.REQUIRED and not human_approved:
        return PolicyDecision(False, "human_approval_required")

    if not execution_enabled:
        return PolicyDecision(False, "dry_run")

    return PolicyDecision(True, "authorized")