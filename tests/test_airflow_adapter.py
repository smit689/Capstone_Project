import httpx
import pytest

from self_healing_cicd.adapters.airflow import AirflowAdapter, AirflowAdapterError
from self_healing_cicd.settings import Settings


def test_health_returns_reported_component_statuses() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/api/v2/monitor/health"
        return httpx.Response(200, json={
            "metadatabase": {"status": "healthy"},
            "scheduler": {"status": "unhealthy"},
            "triggerer": {"status": "healthy"},
            "dag_processor": {"status": "healthy"},
        })

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(Settings(_env_file=None), client=client)
        assert adapter.get_health()["scheduler"] == "unhealthy"


def test_missing_component_is_an_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(Settings(_env_file=None), client=client)
        with pytest.raises(AirflowAdapterError, match="status missing"):
            adapter.get_health()


def test_unreachable_airflow_is_an_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection failed", request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(Settings(_env_file=None), client=client)
        with pytest.raises(AirflowAdapterError, match="request failed"):
            adapter.get_health()



def test_failed_runs_uses_token_and_returns_ids() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/token":
            assert request.method == "POST"
            return httpx.Response(201, json={"access_token": "fake-token"})
        assert request.method == "GET"
        assert request.url.path == "/api/v2/dags/demo_dag/dagRuns"
        assert request.headers["Authorization"] == "Bearer fake-token"
        assert request.url.params["state"] == "failed"
        return httpx.Response(200, json={
            "dag_runs": [{"dag_run_id": "demo-run", "state": "failed"}]
        })

    settings = Settings(
        _env_file=None, airflow_username="demo", airflow_password="fake-password"
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(settings, client=client)
        assert adapter.get_recent_failed_runs("demo_dag") == ["demo-run"]


def test_failed_runs_rejects_bad_token() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"access_token": ""})

    settings = Settings(
        _env_file=None, airflow_username="demo", airflow_password="fake-password"
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(settings, client=client)
        with pytest.raises(AirflowAdapterError, match="invalid token"):
            adapter.get_recent_failed_runs("demo_dag")


def test_failed_runs_rejects_non_failed_state() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/token":
            return httpx.Response(201, json={"access_token": "fake-token"})
        return httpx.Response(200, json={
            "dag_runs": [{"dag_run_id": "demo-run", "state": "success"}]
        })

    settings = Settings(
        _env_file=None, airflow_username="demo", airflow_password="fake-password"
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AirflowAdapter(settings, client=client)
        with pytest.raises(AirflowAdapterError, match="invalid failed run"):
            adapter.get_recent_failed_runs("demo_dag")


def test_failed_runs_refuses_remote_plain_http() -> None:
    settings = Settings(
        _env_file=None,
        airflow_url="http://example.com",
        airflow_username="demo",
        airflow_password="fake-password",
    )
    adapter = AirflowAdapter(settings)
    try:
        with pytest.raises(AirflowAdapterError, match="requires HTTPS"):
            adapter.get_recent_failed_runs("demo_dag")
    finally:
        adapter.close()