import httpx
import pytest

from self_healing_cicd.adapters.airflow import AirflowAdapter, AirflowAdapterError, FailedTask
from self_healing_cicd.settings import Settings


def settings() -> Settings:
    return Settings(
        _env_file=None, airflow_username="demo", airflow_password="fake-password"
    )


def test_failed_tasks_preserves_map_indices() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/token":
            return httpx.Response(201, json={"access_token": "fake-token"})
        assert request.url.path == "/api/v2/dags/demo_dag/dagRuns/demo-run/taskInstances"
        assert request.url.params["state"] == "failed"
        assert request.headers["Authorization"] == "Bearer fake-token"
        return httpx.Response(200, json={
            "total_entries": 2,
            "task_instances": [
                {"task_id": "probe", "map_index": 0, "state": "failed"},
                {"task_id": "probe", "map_index": 1, "state": "failed"},
            ],
        })

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(settings(), client=client)
        assert adapter.get_failed_tasks("demo_dag", "demo-run") == [
            FailedTask("probe", 0), FailedTask("probe", 1)
        ]


def test_failed_tasks_rejects_incomplete_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/token":
            return httpx.Response(201, json={"access_token": "fake-token"})
        return httpx.Response(200, json={
            "total_entries": 21,
            "task_instances": [],
        })

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(settings(), client=client)
        with pytest.raises(AirflowAdapterError, match="incomplete"):
            adapter.get_failed_tasks("demo_dag", "demo-run")


def test_failed_tasks_rejects_non_failed_state() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/token":
            return httpx.Response(201, json={"access_token": "fake-token"})
        return httpx.Response(200, json={
            "total_entries": 1,
            "task_instances": [{"task_id": "probe", "map_index": -1, "state": "success"}],
        })

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(settings(), client=client)
        with pytest.raises(AirflowAdapterError, match="invalid failed task"):
            adapter.get_failed_tasks("demo_dag", "demo-run")


def test_failed_tasks_rejects_invalid_run_id() -> None:
    adapter = AirflowAdapter(settings())
    try:
        with pytest.raises(AirflowAdapterError, match="Invalid DAG run ID"):
            adapter.get_failed_tasks("demo_dag", "../other")
    finally:
        adapter.close()