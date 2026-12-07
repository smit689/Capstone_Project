from types import SimpleNamespace

from typer.testing import CliRunner

from self_healing_cicd import cli
from self_healing_cicd.adapters.airflow import AirflowAdapterError
from self_healing_cicd.adapters.argocd import ArgoApplication


def configure_adapters(monkeypatch, fail=False):
    class GitHub:
        def __init__(self, settings):
            pass

        def get_recent_failed_runs(self):
            return []

        def close(self):
            pass

    class Jenkins:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get_latest_build(self, job_name):
            return None

    class Airflow:
        def __init__(self, settings):
            pass

        def get_health(self):
            return {"scheduler": "healthy"}

        def get_recent_failed_runs(self, dag_id):
            assert dag_id == "demo_dag"
            if fail:
                raise AirflowAdapterError("DAG lookup failed")
            return ["demo-run"]

        def close(self):
            pass

    class ArgoCD:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get_applications(self):
            return [ArgoApplication("demo", "Healthy", "Synced")]

    monkeypatch.setattr(cli, "Settings", lambda: SimpleNamespace(traffic_api_url=None))
    monkeypatch.setattr(cli, "GitHubAdapter", GitHub)
    monkeypatch.setattr(cli, "JenkinsAdapter", Jenkins)
    monkeypatch.setattr(cli, "AirflowAdapter", Airflow)
    monkeypatch.setattr(cli, "ArgoCDAdapter", ArgoCD)


def test_detect_reports_failed_airflow_run(monkeypatch):
    configure_adapters(monkeypatch)
    result = CliRunner().invoke(
        cli.app, ["detect", "demo-job", "--airflow-dag-id", "demo_dag"]
    )

    assert result.exit_code == 0
    assert "airflow / demo_dag:demo-run" in result.output


def test_detect_reports_airflow_lookup_error(monkeypatch):
    configure_adapters(monkeypatch, fail=True)
    result = CliRunner().invoke(
        cli.app, ["detect", "demo-job", "--airflow-dag-id", "demo_dag"]
    )

    assert result.exit_code == 1
    assert "Check failed: Airflow: DAG lookup failed" in result.output