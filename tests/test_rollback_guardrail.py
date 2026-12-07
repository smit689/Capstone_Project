from pathlib import Path

import pytest
from pydantic import ValidationError

from self_healing_cicd.runbook import Runbook, load_runbook

RUNBOOK_PATH = Path(__file__).resolve().parents[1] / "config" / "runbook.yaml"


@pytest.mark.parametrize(
    ("risk", "approval", "system"),
    [
        ("low", "none", "argo_cd"),
        ("low", "required", "argo_cd"),
        ("medium", "required", "jenkins"),
    ],
)
def test_rollback_cannot_be_downgraded_or_redirected(risk, approval, system) -> None:
    data = load_runbook(RUNBOOK_PATH).model_dump(mode="json")
    data["actions"]["rollback_argo_deployment"].update(
        risk=risk, approval=approval, system=system
    )

    with pytest.raises(ValidationError, match="Argo CD rollback"):
        Runbook.model_validate(data)


def test_high_risk_rollback_with_approval_is_allowed() -> None:
    data = load_runbook(RUNBOOK_PATH).model_dump(mode="json")
    data["actions"]["rollback_argo_deployment"]["risk"] = "high"

    assert Runbook.model_validate(data).actions["rollback_argo_deployment"].approval == "required"