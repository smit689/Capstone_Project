from __future__ import annotations

from dataclasses import dataclass

from self_healing_cicd.adapters.github import GitHubAdapter
from self_healing_cicd.incidents import Incident
from self_healing_cicd.policy import PolicyDecision
from self_healing_cicd.proposal import Proposal
from self_healing_cicd.redaction import sanitize_log


@dataclass(frozen=True)
class EscalationResult:
    issue_url: str
    assignee: str | None


def build_issue_body(incident: Incident, proposal: Proposal | None, decision: PolicyDecision | None) -> str:
    lines = [
        f"**Incident:** `{incident.source}:{incident.external_id}`",
        f"**Summary:** {incident.summary}",
    ]
    if decision is not None:
        lines.append(f"**Why automation stopped:** `{decision.reason}`")
    if proposal is not None:
        lines += [
            f"**Proposed action:** `{proposal.action}` (confidence {proposal.confidence})",
            f"**Suspected root cause:** {proposal.root_cause}",
            f"**Explanation:** {proposal.explanation}",
        ]
    return sanitize_log("\n".join(lines))


def escalate_to_github(
    adapter: GitHubAdapter,
    incident: Incident,
    *,
    proposal: Proposal | None = None,
    decision: PolicyDecision | None = None,
    commit_sha: str | None = None,
) -> EscalationResult:
    """Open a GitHub issue with the diagnosis and assign the last commit's author."""
    assignee = adapter.get_commit_author(commit_sha) if commit_sha else None
    url = adapter.create_issue(
        f"[self-healing] {incident.summary}",
        build_issue_body(incident, proposal, decision),
        assignee=assignee,
    )
    return EscalationResult(url, assignee)
