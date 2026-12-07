from pathlib import Path

from self_healing_cicd.audit import AuditLog
from self_healing_cicd.guard import authorize_and_audit
from self_healing_cicd.runbook import Runbook

runbook = Runbook.model_validate({
    "version": 1,
    "actions": {
        "rerun_fictional_test": {
            "system": "fictional_ci",
            "risk": "low",
            "approval": "none",
            "max_attempts": 1,
            "preconditions": ["fictional_check"],
        },
    },
})

result = authorize_and_audit(
    runbook,
    AuditLog(Path("data/fictional_audit.sqlite3")),
    "demo:1",
    "rerun_fictional_test",
    prior_attempts=0,
    precondition_checkers={},
    execution_enabled=True,
)
print("Authorized:", result.allowed)
print("Reason:", result.reason)
print("Audit file: data/fictional_audit.sqlite3")