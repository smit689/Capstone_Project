from __future__ import annotations

from dataclasses import dataclass

from self_healing_cicd.adapters.argocd import ArgoApplication
from self_healing_cicd.adapters.github import FailedRun


@dataclass(frozen=True)
class Incident:
    source: str
    external_id: str
    summary: str


def argocd_incidents(applications: list[ArgoApplication]) -> list[Incident]:
    return [
        Incident(
            "argo_cd",
            application.name,
            f"Argo CD application {application.name}: "
            f"health={application.health}, sync={application.sync}",
        )
        for application in applications
        if application.health != "Healthy" or application.sync != "Synced"
    ]


def traffic_incident(healthy: bool) -> Incident | None:
    if not healthy:
        return Incident("traffic_api", "service", "Traffic service health probe failed")
    return None


def github_incidents(runs: list[FailedRun]) -> list[Incident]:
    return [
        Incident("github_actions", str(run.id), f"Failed workflow: {run.name}")
        for run in runs
    ]


def jenkins_incident(job_name: str, build: dict[str, object] | None) -> Incident | None:
    if build is None or build["building"] or build["result"] != "FAILURE":
        return None
    return Incident("jenkins", f"{job_name}:{build['number']}", f"Failed build: {job_name}")


def airflow_health_incidents(health: dict[str, str]) -> list[Incident]:
    return [
        Incident("airflow_health", component, f"{component} status: {status}")
        for component, status in health.items()
        if status != "healthy"
    ]


def airflow_run_incidents(dag_id: str, run_ids: list[str]) -> list[Incident]:
    return [
        Incident("airflow", f"{dag_id}:{run_id}", f"Failed DAG run: {dag_id}")
        for run_id in run_ids
    ]