from types import SimpleNamespace

from typer.testing import CliRunner

from self_healing_cicd import cli
from self_healing_cicd.adapters.argocd import ArgoApplication
from self_healing_cicd.adapters.github import GitHubAdapterError


def test_detect_reports_unreachable_github(monkeypatch) -> None:
    class BrokenGitHub:
        def __init__(self, settings):
            pass

        def get_recent_failed_runs(self):
            raise GitHubAdapterError("GitHub API request failed")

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
    monkeypatch.setattr(cli, "GitHubAdapter", BrokenGitHub)
    monkeypatch.setattr(cli, "JenkinsAdapter", Jenkins)
    monkeypatch.setattr(cli, "AirflowAdapter", Airflow)
    monkeypatch.setattr(cli, "ArgoCDAdapter", ArgoCD)

    result = CliRunner().invoke(cli.app, ["detect", "example"])

    assert result.exit_code == 1
    assert "Check failed: GitHub" in result.output
    assert "Argo CD applications checked: 1" in result.output
    assert "Traffic API: not configured" in result.output


def test_detect_reports_unhealthy_argocd_and_traffic(monkeypatch) -> None:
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

        def close(self):
            pass

    class UnhealthyArgoCD:
        def __init__(self, settings):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get_applications(self):
            return [ArgoApplication("demo", "Degraded", "OutOfSync")]

    class UnhealthyTraffic:
        def __init__(self, settings):
            pass

        def is_healthy(self):
            return False

        def close(self):
            pass

    monkeypatch.setattr(
        cli, "Settings", lambda: SimpleNamespace(traffic_api_url="http://127.0.0.1:8101")
    )
    monkeypatch.setattr(cli, "GitHubAdapter", GitHub)
    monkeypatch.setattr(cli, "JenkinsAdapter", Jenkins)
    monkeypatch.setattr(cli, "AirflowAdapter", Airflow)
    monkeypatch.setattr(cli, "ArgoCDAdapter", UnhealthyArgoCD)
    monkeypatch.setattr(cli, "TrafficHealthAdapter", UnhealthyTraffic)

    result = CliRunner().invoke(cli.app, ["detect", "demo-job"])

    assert result.exit_code == 0, result.output
    assert "argo_cd / demo: Argo CD application demo: health=Degraded, sync=OutOfSync" in result.output
    assert "traffic_api / service: Traffic service health probe failed" in result.output