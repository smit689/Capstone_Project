from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from self_healing_cicd.runbook import Runbook


class ProposalError(ValueError):
    pass


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str = Field(min_length=1, max_length=128)
    root_cause: str = Field(min_length=1, max_length=1000)
    evidence: list[Annotated[str, Field(min_length=1, max_length=500)]] = Field(
        min_length=1, max_length=10
    )
    explanation: str = Field(min_length=1, max_length=2000)
    confidence: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)


def parse_proposal(response_text: str, runbook: Runbook) -> Proposal:
    try:
        proposal = Proposal.model_validate_json(response_text)
    except ValidationError as exc:
        raise ProposalError("Model response has an invalid proposal format") from exc

    if proposal.action != "escalate" and proposal.action not in runbook.actions:
        raise ProposalError("Model proposed an action outside the runbook")
    return proposal