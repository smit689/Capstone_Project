from typer.testing import CliRunner

from self_healing_cicd import cli
from self_healing_cicd.adapters.airflow import AirflowAdapterError


def test_failed_runs_command_lists_results(monkeypatch) -> None:
    closed = []

    class FakeAdapter:
        def __init__(self, settings):
            pass

        def get_recent_failed_runs(self, dag_id):
            assert dag_id == "demo_dag"
            return ["demo-run"]

        def close(self):
            closed.append(True)

    monkeypatch.setattr(cli, "Settings", lambda: object())
    monkeypatch.setattr(cli, "AirflowAdapter", FakeAdapter)
    result = CliRunner().invoke(cli.app, ["airflow-failed-runs", "demo_dag"])

    assert result.exit_code == 0
    assert "Recent failed runs: 1" in result.output
    assert "demo-run" in result.output
    assert closed == [True]


def test_failed_runs_command_reports_errors(monkeypatch) -> None:
    closed = []

    class FakeAdapter:
        def __init__(self, settings):
            pass

        def get_recent_failed_runs(self, dag_id):
            raise AirflowAdapterError("DAG not found")

        def close(self):
            closed.append(True)

    monkeypatch.setattr(cli, "Settings", lambda: object())
    monkeypatch.setattr(cli, "AirflowAdapter", FakeAdapter)
    result = CliRunner().invoke(cli.app, ["airflow-failed-runs", "missing_dag"])

    assert result.exit_code == 1
    assert "DAG not found" in result.output
    assert closed == [True]