import json
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from self_healing_cicd.openai_investigator import InvestigationError, OpenAIInvestigator
from self_healing_cicd.runbook import load_runbook
from self_healing_cicd.settings import Settings

RUNBOOK_PATH = Path(__file__).resolve().parents[1] / "config" / "runbook.yaml"


def model_settings() -> Settings:
    return Settings(
        _env_file=None,
        model_provider="openai",
        model_name="fictional-model",
        model_api_key=SecretStr("fictional-api-key"),
        jenkins_token=SecretStr("fictional-jenkins-token"),
    )


def test_fictional_evidence_is_redacted_and_proposal_parsed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        evidence = body["messages"][1]["content"]
        assert "fictional-jenkins-token" not in evidence
        assert "fictional-password" not in evidence
        assert "[REDACTED]" in evidence
        assert "root_cause" in body["messages"][0]["content"]
        assert "confidence" in body["messages"][0]["content"]
        return httpx.Response(200, json={"choices": [{"message": {"content": (
            '{"action":"escalate","root_cause":"Unknown","evidence":["Fictional test"],'
            '"explanation":"Needs review","confidence":0.2}'
        )}}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        investigator = OpenAIInvestigator(model_settings(), client=client)
        proposal = investigator.investigate(
            "fictional-jenkins-token password=fictional-password",
            load_runbook(RUNBOOK_PATH),
        )
        assert proposal.action == "escalate"


def test_unlisted_model_action_is_rejected() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": (
            '{"action":"run_shell_command","root_cause":"Unknown","evidence":["Fictional test"],'
            '"explanation":"Invalid","confidence":0.1}'
        )}}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        investigator = OpenAIInvestigator(model_settings(), client=client)
        with pytest.raises(InvestigationError, match="invalid proposal"):
            investigator.investigate("fictional test", load_runbook(RUNBOOK_PATH))


def test_provider_error_is_not_treated_as_a_proposal() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        investigator = OpenAIInvestigator(model_settings(), client=client)
        with pytest.raises(InvestigationError, match="HTTP 503"):
            investigator.investigate("fictional test", load_runbook(RUNBOOK_PATH))