from self_healing_cicd.adapters.github import FailedRun
from self_healing_cicd.incidents import (
    Incident,
    airflow_health_incidents,
    github_incidents,
    jenkins_incident,
)


def test_failed_github_run_becomes_incident() -> None:
    runs = [FailedRun(123, "CI", "failure", "https://example.test/run/123")]
    assert github_incidents(runs) == [
        Incident("github_actions", "123", "Failed workflow: CI")
    ]


def test_only_completed_failed_jenkins_build_becomes_incident() -> None:
    assert jenkins_incident("traffic", None) is None
    assert jenkins_incident("traffic", {"number": 1, "building": True, "result": None}) is None
    assert jenkins_incident("traffic", {"number": 2, "building": False, "result": "SUCCESS"}) is None
    assert jenkins_incident("traffic", {"number": 3, "building": False, "result": "FAILURE"}) == (
        Incident("jenkins", "traffic:3", "Failed build: traffic")
    )


def test_nonhealthy_airflow_components_become_incidents() -> None:
    assert airflow_health_incidents({"scheduler": "healthy", "triggerer": "unhealthy"}) == [
        Incident("airflow_health", "triggerer", "triggerer status: unhealthy")
    ]