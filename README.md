# Self-Healing CI/CD Operations Agent

Project	Self-Healing CI/CD Operations Agent
Owner	Smita Hande
GitHub Repository	https://github.com/smit689/Capstone_Project

The Self-Healing CI/CD Operations Agent is a live, AI-assisted remediation platform for detecting failures across DevOps systems, investigating possible causes, enforcing governance controls, and carrying out approved recovery actions.

It integrates with GitHub, Jenkins, Argo CD, Kubernetes, Apache Airflow, and OpenAI. GitHub, Argo CD, and Kubernetes are used in a GitOps deployment model.

> **Core principle:** The model proposes. Deterministic code decides.
>
> AI provides investigation and remediation recommendations. Policy-driven code, versioned runbooks, approvals, and guardrails determine whether an action is allowed.

## Architecture

```mermaid
flowchart TD
    GitHub -->|events and repository metadata| Agent[Self-Healing Agent<br/>Python]
    Jenkins -->|build status| Agent
    ArgoCD[Argo CD] -->|deployment health and sync status| Agent
    Airflow[Apache Airflow] -->|DAG and task status| Agent
    Agent <-->|investigation and recommendations| OpenAI
    Agent -->|approved recovery actions| Jenkins
    Agent -->|approved recovery actions| ArgoCD
    Agent -->|approved recovery actions| Airflow
    GitHub -->|GitOps source| ArgoCD
    ArgoCD -->|sync and rollback| Cluster[Kubernetes<br/>Kind cluster]
    Cluster --> TrafficAPI[capstone-traffic-api]
```

## Objectives

- Detect operational failures.
- Investigate incidents using AI.
- Enforce policy-based recovery controls and require approval where appropriate.
- Execute safe remediation actions.
- Maintain audit evidence and track remediation history.
- Reduce manual operational effort.

## Live integrations

The following capabilities and outcomes were reported as verified during project validation.

### GitHub

- Repository integration and API authentication.
- Failed workflow detection, commit metadata lookup, and changed-file analysis.
- Issue creation.

Verified repository: [`smit689/Capstone_Project`](https://github.com/smit689/Capstone_Project).

Example validated outcome: [GitHub issue created successfully](https://github.com/smit689/Capstone_Project/issues/1).

### Jenkins

- Live API authentication, job discovery, build execution, and build monitoring.
- Verified job: `route-eta-service`.
- Demonstrated outcome: Build #2 triggered successfully.

### Argo CD

- API authentication, application discovery, health and sync monitoring, revision tracking, and deployment rollback.
- Verified application: `capstone-traffic-api`.
- Demonstrated recovery: Healthy → Bad deployment → Degraded → Rollback → Healthy.

### Kubernetes

- Environment: Kind cluster, namespace `capstone-demo`.
- Deployment and service creation, pod monitoring, rolling updates, and recovery after rollback.

### Apache Airflow 3

- Environment: Apache Airflow 3.4.0.
- Health monitoring, authentication, token generation, DAG discovery, and API access.
- Validated health services: Metadatabase, Scheduler, Triggerer, and DAG Processor.

### OpenAI

Used for failure investigation, incident categorization, root-cause analysis, and remediation recommendations. Guardrails prevent AI suggestions from bypassing policy controls.

## Key components

| Component | Files | Responsibility |
|---|---|---|
| Investigation engine | `openai_investigator.py` | Incident analysis, root-cause assessment, and action proposals |
| Policy engine | `policy.py`, `guard.py`, `runbook.py` | Allow-listed actions, approval requirements, retry limits, and safety enforcement |
| Workflow engine | `workflow.py` | Incident orchestration, remediation execution, validation, and escalation |
| Audit framework | `audit.py`, `incident_store.py` | Audit records, incident memory, and historical outcomes |

These modules are under `src/self_healing_cicd/`.

## Runbook governance

Recovery actions are controlled through a versioned runbook. Only explicitly approved actions are allowed. Example action settings:

```yaml
retry_pipeline:
  approval: false
  max_attempts: 3

rollback_deployment:
  approval: true
  max_attempts: 1

rerun_airflow_dag:
  approval: false
  max_attempts: 2
```

## Demonstrated recovery scenarios

### GitHub incident escalation

Failure detection and analysis were followed by automatic GitHub issue creation and audit evidence generation.

### Jenkins recovery

The `route-eta-service` job was discovered, a build was triggered through the API, and its status was validated.

### Argo CD recovery

A configuration change intentionally introduced deployment degradation. The observed state was `CrashLoopBackOff` with Argo CD reporting `Degraded`. A rollback restored the application to `Healthy` and `Synced`.

### Airflow validation

Authentication, token generation, DAG discovery, and health monitoring were validated using Apache Airflow 3.4 API endpoints.

## Configuration

Create a local `.env` file and fill in the values for your environment:

```dotenv
SHCICD_MODEL_PROVIDER=openai
SHCICD_MODEL_API_KEY=<key>

SHCICD_GITHUB_REPO=smit689/Capstone_Project
SHCICD_GITHUB_TOKEN=<token>

SHCICD_JENKINS_URL=http://127.0.0.1:8080
SHCICD_JENKINS_USERNAME=<user>
SHCICD_JENKINS_TOKEN=<token>

SHCICD_ARGOCD_URL=http://localhost:8081
SHCICD_ARGOCD_TOKEN=<token>

SHCICD_AIRFLOW_URL=http://127.0.0.1:8082
SHCICD_AIRFLOW_USERNAME=<user>
SHCICD_AIRFLOW_PASSWORD=<password>
```

**Never commit `.env` or paste real credentials into chat.** Keep secrets local; `.env` is excluded by `.gitignore`. The repository includes `.env.example` as a template.

## Tests and code quality

Reported validation results:

```bat
python -m pytest
```

**Result:** 141 passed.

```bat
ruff check .
```

**Result:** All checks passed.

## Technology stack

- Python 3.12
- OpenAI
- GitHub REST API
- Jenkins REST API
- Argo CD API
- Kubernetes (Kind)
- Apache Airflow 3.4
- Docker Desktop
- Pytest and Ruff
- YAML runbooks

## Repository structure

```text
.
├── config/
├── deploy/
│   ├── argocd-application.yaml
│   └── traffic-api/
├── docs/
│   ├── DESIGN.md
│   └── REQUIREMENTS_STATUS.md
├── scripts/
├── src/
│   └── self_healing_cicd/
├── tests/
└── traffic_api/
```

## Results

The project reports validated live integrations across GitHub, Jenkins, Argo CD, Kubernetes, and Airflow, and demonstrates AI-assisted investigation, GitHub issue creation, Jenkins build execution, GitOps deployment management, Argo CD synchronization and rollback, Kubernetes deployment recovery, Airflow API integration, and policy-driven remediation.

## Conclusion

The Self-Healing CI/CD Operations Agent demonstrates autonomous operational recovery across multiple DevOps platforms. It combines AI-assisted decision support with deterministic policy enforcement to provide controlled, auditable remediation workflows integrated with CI/CD infrastructure.
