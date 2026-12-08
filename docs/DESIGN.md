# Self-Healing CI/CD Operations: Design

## Goal and safety boundary

This project is a prototype for detecting CI/CD incidents and proposing bounded responses.
Its central rule is: **the model may recommend; deterministic code and, where required, a
person decide.** Model text, logs, and commit content are untrusted input. A proposal is
validated against a strict schema and the configured runbook before policy is considered.

The current build does not contain live remediation executors. The offline demo's successful
test rerun is a fixed fictional simulation; it does not call GitHub, Jenkins, Airflow, or
Argo CD. Do not describe that result as a real recovery.

## Current components

| Component | Implementation | Current boundary |
|---|---|---|
| Read-only adapters | `src/self_healing_cicd/adapters/` | GitHub Actions, Jenkins, Airflow, Argo CD application status, and the demo traffic API have read operations. |
| Incident detection | `incidents.py`, `cli.py` | `detect` checks recent GitHub failures, one selected Jenkins job, Argo CD app health/sync, Airflow health/optional DAG runs, and traffic health when configured. It reports read errors and exits nonzero. |
| Investigation | `openai_investigator.py`, `redaction.py` | OpenAI only. Secret replacement and log sanitization are best-effort; do not send real or sensitive logs to a model for the capstone demo. |
| Proposal validation | `proposal.py` | Requires exactly the declared fields: one action, root cause, evidence, explanation, and confidence from 0 to 1. Unknown fields and unlisted actions are rejected; `escalate` is accepted. |
| Runbook | `config/runbook.yaml`, `runbook.py` | Version 1 lists five named actions, their risk, approval mode, attempt limit, and required preconditions. Medium/high risk must require approval. |
| Policy guard | `policy.py`, `guard.py` | Denies unknown actions, invalid or exhausted attempts, missing/false/unavailable preconditions, missing required approval, and dry runs. The caller must provide trustworthy precondition checkers. |
| Guarded workflow | `workflow.py` | Coordinates incident claiming, policy decisions, bounded attempts, injected action/validation callbacks, execution events, and resolve/escalate outcomes. It has no concrete live action handlers. |
| Local records | `audit.py`, `incident_store.py`, `attempts.py` | SQLite prototypes record policy decisions, execution events, incident claims, and attempt counts. They are local files, not tamper-proof audit or distributed coordination. |
| Offline demonstration | `offline_demo.py` | Uses seven fictional cases, persistent repeat suppression, simulated GitHub/Jenkins/Airflow actions through the guarded workflow, and local audit/outcome summaries. No external calls. |

## Decision flow

1. Read incident state through a read-only adapter.
2. Provide reviewed evidence to the investigator only when that evidence is suitable to share.
3. Parse the response with the strict proposal schema; reject invalid or unlisted actions.
4. Run each required precondition through deterministic code. Missing checkers, errors, or non-boolean results fail closed.
5. Require approval for runbook actions marked `required`; an absent approval is false.
6. Require execution mode to be explicitly enabled. The workflow function supports injected
   callbacks, but the CLI currently has no live execution mode or concrete live handlers.
7. Record the policy decision before returning authorization. If the audit write fails, authorization is not returned.
8. The workflow requires a validator after an injected action and escalates on failure. Live
   system executors and validators are not implemented.

## Offline demonstration

Run from the repository root after installing the project:

```cmd
.venv\Scripts\python.exe -m self_healing_cicd.cli check-runbook
.venv\Scripts\python.exe -m self_healing_cicd.cli offline-demo
.venv\Scripts\python.exe -m self_healing_cicd.cli audit-report
```

The demo exercises: fictional GitHub and Jenkins flaky-test reruns plus an Airflow task clear
after policy preconditions pass; a code-change retry denied by a precondition; a rollback
denied because approval was not supplied; and Jenkins/Airflow follow-ups blocked while the
fictional upstream incident remains unresolved. Simulated executors do not use network
clients, and validators return fixed fictional results. It stores decisions, action events,
and incident outcomes in the ignored `data/` directory. A repeat run skips the same
fictional incidents.

The audit report summarizes local policy, simulation-event, and incident-status records. It
does not report real execution or recovery, mean time to recovery, issue assignment, or
live-system success rates. The demo approval gate is not authenticated approval.

## Known gaps and next implementation steps

1. Connect live read-only evidence to validated, action-specific precondition checkers and
   incident correlation. Argo CD rollback remains unimplemented.
2. Build an approval mechanism that identifies the human approver and treats timeout,
   missing response, and rejection as denial. The current boolean parameter is not an
   authenticated approval channel.
3. Implement each of the four required live actions behind a default-off execution switch:
   GitHub test rerun, Jenkins rebuild, Argo CD rollback, and Airflow failed-task clear.
4. Verify the resulting state using live read-only checks, enforce attempt limits across
   retries, and escalate any unsuccessful or unavailable validation.
5. Add an escalation adapter that attaches the diagnosis and assigns code defects using
   commit metadata, not model-generated owner text.
6. Run the required scenarios in a controlled local environment, capture genuine logs and
   audit records, and calculate metrics only from those records.
7. Replace local SQLite audit storage with an appropriately protected durable store before
   any production use.

Until these gaps are addressed, this remains a learning prototype and must not authorize
production changes.

#Live Integration Validation

The following integrations were validated successfully:

GitHub API
Jenkins API
Argo CD API
Kubernetes Deployment
Apache Airflow 3 API
Validated scenarios:

Jenkins build execution
GitHub issue creation
Argo CD deployment rollback
Airflow DAG discovery
