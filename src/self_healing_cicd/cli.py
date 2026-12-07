from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Annotated

import typer

from self_healing_cicd import __version__
from self_healing_cicd.adapters.airflow import AirflowAdapter, AirflowAdapterError
from self_healing_cicd.adapters.argocd import ArgoCDAdapter, ArgoCDAdapterError
from self_healing_cicd.adapters.github import GitHubAdapter, GitHubAdapterError
from self_healing_cicd.adapters.jenkins import JenkinsAdapter, JenkinsAdapterError
from self_healing_cicd.adapters.traffic import TrafficHealthAdapter, TrafficHealthError
from self_healing_cicd.audit import AuditLog
from self_healing_cicd.incident_store import IncidentStore
from self_healing_cicd.incidents import (
    airflow_health_incidents,
    airflow_run_incidents,
    argocd_incidents,
    github_incidents,
    jenkins_incident,
    traffic_incident,
)
from self_healing_cicd.offline_demo import run_offline_demo
from self_healing_cicd.proposal import ProposalError
from self_healing_cicd.runbook import RunbookLoadError, load_runbook
from self_healing_cicd.settings import Settings

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Guarded, AI-assisted remediation for CI/CD operations."""


@app.command()
def version() -> None:
    """Show the CLI version."""
    typer.echo(__version__)


@app.command("check-runbook")
def check_runbook(
    path: Annotated[
        Path,
        typer.Option(help="Path to the runbook YAML file."),
    ] = Path("config/runbook.yaml"),
) -> None:
    """Validate the runbook and list its allowed actions."""
    try:
        runbook = load_runbook(path)
    except RunbookLoadError as exc:
        raise typer.BadParameter(str(exc)) from exc

    typer.echo(f"Runbook v{runbook.version}: {len(runbook.actions)} allow-listed actions")
    for action_id, rule in sorted(runbook.actions.items()):
        typer.echo(
            f"  {action_id}: system={rule.system}, risk={rule.risk.value}, "
            f"approval={rule.approval.value}, max_attempts={rule.max_attempts}"
        )


@app.command("offline-demo")
def offline_demo(
    runbook_path: Annotated[
        Path, typer.Option(help="Path to the runbook YAML file.")
    ] = Path("config/runbook.yaml"),
    audit_path: Annotated[
        Path, typer.Option(help="Local SQLite file for fictional policy decisions.")
    ] = Path("data/offline_demo_audit.sqlite3"),
) -> None:
    """Demonstrate fictional incidents without network access or live remediation."""
    try:
        results = run_offline_demo(load_runbook(runbook_path), audit_path)
    except (RunbookLoadError, ProposalError, OSError, sqlite3.Error) as exc:
        typer.echo(f"Offline demo failed: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo("OFFLINE DEMO: fictional evidence; no AI or live system calls/actions.")
    if not results:
        typer.echo("No new fictional incidents; all scenarios were already recorded.")
    for result in results:
        typer.echo(f"\n{result.scenario}: {result.incident.summary}")
        typer.echo(f"  Proposed action: {result.proposal.action}")
        typer.echo(f"  Fictional root cause: {result.proposal.root_cause}")
        typer.echo(f"  Fictional confidence: {result.proposal.confidence:.0%}")
        for item in result.proposal.evidence:
            typer.echo(f"  Fictional evidence: {item}")
        typer.echo(f"  Dry-run policy: {result.dry_run_decision.reason}")
        typer.echo(f"  Execution-mode policy: {result.decision.reason}")
        typer.echo(f"  Fictional workflow outcome: {result.workflow_status}")
        if result.simulated_validation is not None:
            typer.echo(
                "  Offline-only simulated action: "
                f"{'validation passed' if result.simulated_validation else 'validation failed'} "
                "(fictional, not live)"
            )
    typer.echo(f"\nFictional decisions recorded in: {audit_path}")


@app.command("audit-report")
def audit_report(
    audit_path: Annotated[
        Path, typer.Option(help="SQLite audit database created by the offline demo.")
    ] = Path("data/offline_demo_audit.sqlite3"),
) -> None:
    """Summarize local decisions and simulation records, not live remediation success."""
    try:
        audit = AuditLog(audit_path)
        total, allowed, denied, reasons = audit.decision_summary()
        event_total, started, succeeded, failed = audit.execution_summary()
        in_progress, resolved, escalated = IncidentStore(audit_path).status_summary()
    except (OSError, sqlite3.Error) as exc:
        typer.echo(f"Cannot read audit database: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo("Local workflow summary (not evidence of live execution or recovery)")
    typer.echo(f"Recorded decisions: {total}")
    typer.echo(f"Authorized: {allowed}")
    typer.echo(f"Denied: {denied}")
    for reason, count in reasons:
        typer.echo(f"  {reason}: {count}")
    typer.echo(
        f"Recorded action events: {event_total} "
        f"(started={started}, succeeded={succeeded}, failed={failed})"
    )
    typer.echo(
        f"Fictional incident outcomes: resolved={resolved}, escalated={escalated}, "
        f"in_progress={in_progress}"
    )


@app.command("jenkins-jobs")
def jenkins_jobs() -> None:
    """List Jenkins jobs using read-only API access."""
    try:
        with JenkinsAdapter(Settings()) as adapter:
            jobs = adapter.get_jobs()
    except JenkinsAdapterError as exc:
        raise typer.BadParameter(str(exc)) from exc

    typer.echo(f"Jenkins jobs: {len(jobs)}")
    for job in jobs:
        typer.echo(f"  {job.name}: {job.color or 'unknown'}")


@app.command("jenkins-build")
def jenkins_build(job_name: str) -> None:
    """Show the latest build for a top-level Jenkins job."""
    try:
        with JenkinsAdapter(Settings()) as adapter:
            build = adapter.get_latest_build(job_name)
    except JenkinsAdapterError as exc:
        raise typer.BadParameter(str(exc)) from exc

    if build is None:
        typer.echo("No builds found.")
    else:
        typer.echo(
            f"Build #{build['number']}: result={build['result']}, "
            f"building={build['building']}"
        )


@app.command("argocd-applications")
def argocd_applications() -> None:
    """Read Argo CD application health and sync status."""
    try:
        with ArgoCDAdapter(Settings()) as adapter:
            applications = adapter.get_applications()
    except ArgoCDAdapterError as exc:
        typer.echo(f"Argo CD check failed: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    typer.echo(f"Argo CD applications: {len(applications)}")
    for application in applications:
        typer.echo(
            f"  {application.name}: health={application.health}, sync={application.sync}"
        )
    if argocd_incidents(applications):
        raise typer.Exit(code=1)


@app.command("airflow-health")
def airflow_health() -> None:
    """Read Airflow component health."""
    adapter = AirflowAdapter(Settings())
    try:
        health = adapter.get_health()
    except AirflowAdapterError as exc:
        typer.echo(f"Airflow health check failed: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        adapter.close()

    for component, status in health.items():
        typer.echo(f"{component}: {status}")
    if any(status != "healthy" for status in health.values()):
        raise typer.Exit(code=1)


@app.command("github-failures")
def github_failures() -> None:
    """List up to 20 recent failed GitHub Actions runs."""
    try:
        adapter = GitHubAdapter(Settings())
    except GitHubAdapterError as exc:
        typer.echo(f"GitHub configuration error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    try:
        runs = adapter.get_recent_failed_runs()
    except GitHubAdapterError as exc:
        typer.echo(f"GitHub request failed: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        adapter.close()

    typer.echo(f"Recent failed runs: {len(runs)}")
    for run in runs:
        typer.echo(f"  {run.id}: {run.name} — {run.url}")


@app.command("detect")
def detect(job_name: str, airflow_dag_id: str | None = None) -> None:
    """Detect failures without performing remediation."""
    settings = Settings()
    incidents = []
    errors = []

    try:
        github = GitHubAdapter(settings)
        try:
            incidents.extend(github_incidents(github.get_recent_failed_runs()))
        finally:
            github.close()
    except GitHubAdapterError as exc:
        errors.append(f"GitHub: {exc}")

    try:
        with JenkinsAdapter(settings) as jenkins:
            incident = jenkins_incident(job_name, jenkins.get_latest_build(job_name))
            if incident is not None:
                incidents.append(incident)
    except JenkinsAdapterError as exc:
        errors.append(f"Jenkins: {exc}")

    try:
        with ArgoCDAdapter(settings) as argocd:
            applications = argocd.get_applications()
            incidents.extend(argocd_incidents(applications))
            typer.echo(f"Argo CD applications checked: {len(applications)}")
    except ArgoCDAdapterError as exc:
        errors.append(f"Argo CD: {exc}")

    airflow = AirflowAdapter(settings)
    try:
        incidents.extend(airflow_health_incidents(airflow.get_health()))
        if airflow_dag_id is not None:
            runs = airflow.get_recent_failed_runs(airflow_dag_id)
            incidents.extend(airflow_run_incidents(airflow_dag_id, runs))
    except AirflowAdapterError as exc:
        errors.append(f"Airflow: {exc}")
    finally:
        airflow.close()

    if settings.traffic_api_url is None:
        typer.echo("Traffic API: not configured")
    else:
        try:
            traffic = TrafficHealthAdapter(settings)
            try:
                healthy = traffic.is_healthy()
            finally:
                traffic.close()
            if healthy:
                typer.echo("Traffic API: healthy")
            else:
                typer.echo("Traffic API: unhealthy")
                incident = traffic_incident(healthy)
                if incident is not None:
                    incidents.append(incident)
        except TrafficHealthError as exc:
            errors.append(f"Traffic API: {exc}")

    typer.echo(f"Detected incidents: {len(incidents)}")
    for incident in incidents:
        typer.echo(f"  {incident.source} / {incident.external_id}: {incident.summary}")
    if airflow_dag_id is None:
        typer.echo("Airflow DAG runs: not checked")
    for error in errors:
        typer.echo(f"Check failed: {error}", err=True)
    if errors:
        raise typer.Exit(code=1)


@app.command("airflow-failed-runs")
def airflow_failed_runs(dag_id: str) -> None:
    """List up to 20 recent failed runs for one Airflow DAG."""
    adapter = AirflowAdapter(Settings())
    try:
        runs = adapter.get_recent_failed_runs(dag_id)
    except AirflowAdapterError as exc:
        typer.echo(f"Airflow DAG check failed: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        adapter.close()

    typer.echo(f"Recent failed runs: {len(runs)}")
    for run_id in runs:
        typer.echo(f"  {run_id}")


@app.command("traffic-health")
def traffic_health() -> None:
    """Check the configured demo traffic service."""
    try:
        adapter = TrafficHealthAdapter(Settings())
        try:
            healthy = adapter.is_healthy()
        finally:
            adapter.close()
    except TrafficHealthError as exc:
        typer.echo(f"Traffic health check failed: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    if not healthy:
        typer.echo("Traffic service: unhealthy", err=True)
        raise typer.Exit(code=1)
    typer.echo("Traffic service: healthy")


@app.command("airflow-failed-tasks")
def airflow_failed_tasks(dag_id: str, run_id: str) -> None:
    """List failed tasks for one Airflow DAG run."""
    adapter = AirflowAdapter(Settings())
    try:
        tasks = adapter.get_failed_tasks(dag_id, run_id)
    except AirflowAdapterError as exc:
        typer.echo(f"Airflow task check failed: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    finally:
        adapter.close()

    typer.echo(f"Failed tasks: {len(tasks)}")
    for task in tasks:
        typer.echo(f"  {task.task_id} (map index: {task.map_index})")


if __name__ == "__main__":
    app()