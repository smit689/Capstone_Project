# Capstone requirements status

This status describes **this repository's implementation only**. Results and evidence from
another person's project are not evidence for this project.

| Requirement | Status | Evidence or remaining work |
|---|---|---|
| Detect CI/CD incidents | Partial | Read-only GitHub, selected Jenkins job, Argo CD app health/sync, Airflow health/optional DAG runs, and configured traffic health are available. Detection is not yet a complete incident workflow. |
| Investigate incident evidence | Partial | OpenAI adapter redacts configured secrets and sanitizes logs best-effort. The offline demo uses fictional input; it does not demonstrate a live investigation. |
| Return one structured proposal | Implemented and tested offline | Strict proposal fields: action, root cause, evidence, explanation, confidence. The model cannot select an action outside the runbook. |
| Deterministic versioned runbook and guard | Implemented and tested offline | Five actions are defined. Missing, failed, or invalid preconditions; required-but-missing approval; exhausted attempts; and dry-run mode deny authorization. |
| Human approval for risky changes | Partial | `approval.py` issues/verifies HMAC-signed, expiring approvals bound to incident, action and approver (unit-tested). Not yet wired into the workflow or an interactive/Slack channel. |
| Execute four allow-listed actions | Simulated offline; not implemented live | The demo uses local callbacks for GitHub rerun, Jenkins rebuild, and Airflow task clear. Argo CD rollback is not simulated; all live action handlers remain absent. |
| Verify a real action and recover cascades | Simulated offline only | Fixed validators record fictional results. Live post-action validation and root-cause-linked cascade handling are still needed. |
| Repeat-run handling and memory | Partial | SQLite incident deduplication works for the fixed offline demo. It is not connected to live `detect` results and does not learn successful real fixes. |
| Audit decisions and calculate results | Partial | SQLite records policy and simulated execution events plus incident outcomes. There are no live execution records or defensible live success/MTTR metrics. |
| Escalate with diagnosis and assign owner | Partial | `escalation.py` + `GitHubAdapter.create_issue/get_commit_author` build a redacted diagnosis issue assigned to the commit author; tested with mocked HTTP only. Not yet wired into `process_proposal`/CLI and not run against live GitHub. |
| Demonstrate required scenarios on live systems | Not demonstrated | Only fictional offline scenarios have been run here. No live system outcomes should be claimed. |
| Design documentation | Implemented for current prototype | See `docs/DESIGN.md`; it records current behavior, safety boundaries, and next steps. |

## Safe demo commands

```cmd
.venv\Scripts\python.exe -m self_healing_cicd.cli check-runbook
.venv\Scripts\python.exe -m self_healing_cicd.cli offline-demo
.venv\Scripts\python.exe -m self_healing_cicd.cli audit-report
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
.venv\Scripts\python.exe -m ruff check src tests scripts
```

Do not use the offline simulation as proof that an external service was changed or recovered.

GitHub Integration      Complete
Jenkins Integration     Complete
Argo CD Integration     Complete
Airflow Integration     Complete
Rollback Validation     Complete
Issue Creation          Complete
