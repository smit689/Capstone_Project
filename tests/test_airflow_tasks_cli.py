from typer.testing import CliRunner

from self_healing_cicd import cli
from self_healing_cicd.adapters.airflow import AirflowAdapterError, FailedTask


def test_failed_tasks_command(monkeypatch):
    closed = []

    class FakeAdapter:
        def __init__(self, settings):
            pass

        def get_failed_tasks(self, dag_id, run_id):
            assert (dag_id, run_id) == ("demo_dag", "demo-run")
            return [FailedTask("probe", 1)]

        def close(self):
            closed.append(True)

    monkeypatch.setattr(cli, "Settings", lambda: object())
    monkeypatch.setattr(cli, "AirflowAdapter", FakeAdapter)
    result = CliRunner().invoke(
        cli.app, ["airflow-failed-tasks", "demo_dag", "demo-run"]
    )

    assert result.exit_code == 0
    assert "probe (map index: 1)" in result.output
    assert closed == [True]


def test_failed_tasks_command_reports_error(monkeypatch):
    class FakeAdapter:
        def __init__(self, settings):
            pass

        def get_failed_tasks(self, dag_id, run_id):
            raise AirflowAdapterError("task list incomplete")

        def close(self):
            pass

    monkeypatch.setattr(cli, "Settings", lambda: object())
    monkeypatch.setattr(cli, "AirflowAdapter", FakeAdapter)
    result = CliRunner().invoke(
        cli.app, ["airflow-failed-tasks", "demo_dag", "demo-run"]
    )

    assert result.exit_code == 1
    assert "task list incomplete" in result.output