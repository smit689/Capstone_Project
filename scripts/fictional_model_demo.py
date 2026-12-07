from self_healing_cicd.openai_investigator import OpenAIInvestigator
from self_healing_cicd.runbook import Runbook
from self_healing_cicd.settings import Settings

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

investigator = OpenAIInvestigator(Settings())
try:
    proposal = investigator.investigate(
        "Fictional example: a made-up test timed out. No real systems are involved.",
        runbook,
    )
    print("Proposed action:", proposal.action)
    print("Explanation:", proposal.explanation)
finally:
    investigator.close()