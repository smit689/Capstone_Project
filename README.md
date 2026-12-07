# Self-Healing CI/CD Capstone

A learning prototype that checks CI/CD incidents against a fixed safety runbook. The model
may suggest an action; deterministic rules decide whether it is allowed.

## Run the demo on Windows

Open Command Prompt or PowerShell in this project folder.

If `.venv` does not exist yet, set it up once:

```cmd
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Then run the whole demo:

```cmd
scripts\run_demo.cmd
```

The script validates the runbook, runs seven fictional scenarios, and prints a local audit
summary. It does not need an API key, `.env` file, internet access, or live Jenkins/Airflow
services. It writes its fictional audit data to `data\simple_demo.sqlite3`.

The demo simulates GitHub and Jenkins test reruns and an Airflow task clear. It also shows
unsafe actions being blocked and incidents marked for escalation. The approval gate is
demonstrated as a policy check only; it is not authenticated human approval.

## Important limitations

- Simulated actions and validation results are fictional; no live job or task is changed.
- Existing service adapters are read-only. Live remediation, authenticated approval,
  GitHub issue creation/owner assignment, and live recovery evidence are not implemented.
- This is a capstone prototype, not a production-ready recovery system. Do not send real or
  sensitive logs to an AI service.

## Tests

```cmd
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
.venv\Scripts\python.exe -m ruff check src tests scripts
```

## Where to look

- `config\runbook.yaml` — allowed actions and their safety conditions.
- `src\self_healing_cicd\` — detection, policy, workflow, and offline demo.
- `tests\` — automated checks.
- `docs\DESIGN.md` and `docs\REQUIREMENTS_STATUS.md` — architecture and remaining work.
