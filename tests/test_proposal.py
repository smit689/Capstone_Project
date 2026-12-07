import json
from pathlib import Path

import pytest

from self_healing_cicd.proposal import ProposalError, parse_proposal
from self_healing_cicd.runbook import load_runbook

RUNBOOK_PATH = Path(__file__).resolve().parents[1] / "config" / "runbook.yaml"
VALID_PROPOSAL = {
    "action": "rerun_github_flaky_test",
    "root_cause": "A test may be flaky",
    "evidence": ["The fictional test timed out"],
    "explanation": "A single bounded retry is in the runbook",
    "confidence": 0.75,
}


def test_allowed_proposal_is_parsed() -> None:
    proposal = parse_proposal(
        json.dumps(VALID_PROPOSAL),
        load_runbook(RUNBOOK_PATH),
    )
    assert proposal.action == "rerun_github_flaky_test"
    assert proposal.root_cause == "A test may be flaky"
    assert proposal.evidence == ["The fictional test timed out"]
    assert proposal.confidence == 0.75


def test_escalation_is_allowed() -> None:
    proposal = parse_proposal(
        json.dumps({**VALID_PROPOSAL, "action": "escalate"}),
        load_runbook(RUNBOOK_PATH),
    )
    assert proposal.action == "escalate"


@pytest.mark.parametrize("response", [
    json.dumps({**VALID_PROPOSAL, "action": "run_shell_command"}),
    json.dumps({**VALID_PROPOSAL, "action": ["escalate"]}),
    json.dumps({**VALID_PROPOSAL, "extra": "value"}),
    json.dumps({**VALID_PROPOSAL, "evidence": []}),
    json.dumps({**VALID_PROPOSAL, "confidence": 1.1}),
    json.dumps({**VALID_PROPOSAL, "confidence": -0.1}),
    'not json',
])
def test_invalid_or_unlisted_proposals_are_rejected(response: str) -> None:
    with pytest.raises(ProposalError):
        parse_proposal(response, load_runbook(RUNBOOK_PATH))