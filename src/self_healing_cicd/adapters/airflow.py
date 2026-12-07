from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

import httpx

from self_healing_cicd.settings import Settings


class AirflowAdapterError(RuntimeError):
    pass


@dataclass(frozen=True)
class FailedTask:
    task_id: str
    map_index: int


class AirflowAdapter:
    def __init__(self, settings: Settings, *, client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._url = settings.airflow_url.rstrip("/")
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=10.0)

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def get_health(self) -> dict[str, str]:
        try:
            response = self._client.get(f"{self._url}/api/v2/monitor/health")
            response.raise_for_status()
            payload = response.json()
        except httpx.RequestError as exc:
            raise AirflowAdapterError("Airflow health request failed") from exc
        except httpx.HTTPStatusError as exc:
            raise AirflowAdapterError(
                f"Airflow health API returned HTTP {response.status_code}"
            ) from exc
        except ValueError as exc:
            raise AirflowAdapterError("Airflow health API returned invalid JSON") from exc

        if not isinstance(payload, dict):
            raise AirflowAdapterError("Airflow health response is invalid")
        result: dict[str, str] = {}
        for name in ("metadatabase", "scheduler", "triggerer", "dag_processor"):
            component = payload.get(name)
            if not isinstance(component, dict) or not isinstance(component.get("status"), str):
                raise AirflowAdapterError(f"Airflow health status missing for {name}")
            result[name] = component["status"]
        return result

    @staticmethod
    def _validate_dag_id(dag_id: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,250}", dag_id) or dag_id in {".", ".."}:
            raise AirflowAdapterError("Invalid DAG ID")

    def _authenticated_get(self, path: str, params: dict[str, str | int]) -> object:
        if not self._settings.airflow_username or not self._settings.airflow_password:
            raise AirflowAdapterError("Set the Airflow username and password in local .env")

        try:
            parsed = urlsplit(self._url)
            valid_url = (
                parsed.username is None
                and parsed.password is None
                and parsed.path in {"", "/"}
                and not parsed.query
                and not parsed.fragment
                and parsed.port != 0
                and (
                    (parsed.scheme == "https" and bool(parsed.hostname))
                    or (
                        parsed.scheme == "http"
                        and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
                    )
                )
            )
        except ValueError as exc:
            raise AirflowAdapterError("Invalid Airflow URL") from exc
        if not valid_url:
            raise AirflowAdapterError("Airflow requires HTTPS or a local HTTP origin")

        try:
            response = self._client.post(
                f"{self._url}/auth/token",
                json={
                    "username": self._settings.airflow_username,
                    "password": self._settings.airflow_password.get_secret_value(),
                },
                follow_redirects=False,
            )
            response.raise_for_status()
            token_payload = response.json()
            if not isinstance(token_payload, dict) or not isinstance(
                token_payload.get("access_token"), str
            ) or not token_payload["access_token"]:
                raise AirflowAdapterError("Airflow returned an invalid token response")

            response = self._client.get(
                f"{self._url}{path}",
                headers={"Authorization": f"Bearer {token_payload['access_token']}"},
                params=params,
                follow_redirects=False,
            )
            response.raise_for_status()
            return response.json()
        except httpx.RequestError as exc:
            raise AirflowAdapterError("Airflow API request failed") from exc
        except httpx.HTTPStatusError as exc:
            raise AirflowAdapterError(f"Airflow API returned HTTP {response.status_code}") from exc
        except ValueError as exc:
            raise AirflowAdapterError("Airflow API returned invalid JSON") from exc

    def get_recent_failed_runs(self, dag_id: str) -> list[str]:
        self._validate_dag_id(dag_id)
        payload = self._authenticated_get(
            f"/api/v2/dags/{quote(dag_id, safe='')}/dagRuns",
            {"state": "failed", "limit": 20, "order_by": "-start_date"},
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("dag_runs"), list):
            raise AirflowAdapterError("Airflow response is missing the DAG runs list")
        runs: list[str] = []
        for item in payload["dag_runs"]:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("dag_run_id"), str)
                or not item["dag_run_id"]
                or item.get("state") != "failed"
            ):
                raise AirflowAdapterError("Airflow returned an invalid failed run")
            runs.append(item["dag_run_id"])
        return runs

    def get_failed_tasks(self, dag_id: str, run_id: str) -> list[FailedTask]:
        self._validate_dag_id(dag_id)
        if (
            not re.fullmatch(r"[A-Za-z0-9_.~:+-]{1,250}", run_id)
            or run_id in {".", "..", "~"}
        ):
            raise AirflowAdapterError("Invalid DAG run ID")
        payload = self._authenticated_get(
            f"/api/v2/dags/{quote(dag_id, safe='')}/dagRuns/"
            f"{quote(run_id, safe='')}/taskInstances",
            {"state": "failed", "limit": 20, "offset": 0},
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("task_instances"), list):
            raise AirflowAdapterError("Airflow response is missing the task instances list")
        total = payload.get("total_entries")
        if type(total) is not int or total < 0:
            raise AirflowAdapterError("Airflow response is missing the task count")
        if total != len(payload["task_instances"]) or total > 20:
            raise AirflowAdapterError("Airflow failed-task list is incomplete")
        tasks: list[FailedTask] = []
        for item in payload["task_instances"]:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("task_id"), str)
                or not item["task_id"]
                or type(item.get("map_index")) is not int
                or item.get("state") != "failed"
            ):
                raise AirflowAdapterError("Airflow returned an invalid failed task")
            tasks.append(FailedTask(task_id=item["task_id"], map_index=item["map_index"]))
        return tasks