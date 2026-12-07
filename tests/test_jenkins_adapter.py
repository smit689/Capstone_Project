import httpx
import pytest
from pydantic import SecretStr

from self_healing_cicd.adapters.jenkins import (
    JenkinsAdapter,
    JenkinsAuthenticationError,
    JenkinsConfigurationError,
    JenkinsJob,
)
from self_healing_cicd.settings import Settings


def settings_with_jenkins_credentials() -> Settings:
    return Settings(
        _env_file=None,
        jenkins_username="test-user",
        jenkins_token=SecretStr("test-only-token"),
    )


def test_get_jobs_uses_authenticated_read_only_api() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/api/json"
        assert request.url.params["tree"] == "jobs[name,color]"
        assert request.headers["authorization"].startswith("Basic ")
        return httpx.Response(200, json={"jobs": [{"name": "traffic-api", "color": "blue"}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = JenkinsAdapter(settings_with_jenkins_credentials(), client=client)
        assert adapter.get_jobs() == [JenkinsJob(name="traffic-api", color="blue")]


def test_missing_credentials_prevent_api_access() -> None:
    with pytest.raises(JenkinsConfigurationError, match="SHCICD_JENKINS_USERNAME"):
        JenkinsAdapter(Settings(_env_file=None))


def test_forbidden_response_is_reported_without_body_or_credentials() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, text="sensitive server detail")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = JenkinsAdapter(settings_with_jenkins_credentials(), client=client)
        with pytest.raises(JenkinsAuthenticationError) as error:
            adapter.get_jobs()

    assert "sensitive server detail" not in str(error.value)
    assert "test-only-token" not in str(error.value)

def test_get_latest_build_reads_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/job/route-eta-service/api/json"
        return httpx.Response(
            200, json={"lastBuild": {"number": 1, "result": "FAILURE", "building": False}}
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = JenkinsAdapter(settings_with_jenkins_credentials(), client=client)
        assert adapter.get_latest_build("route-eta-service") == {
            "number": 1, "result": "FAILURE", "building": False
        }


def test_get_latest_build_rejects_missing_result() -> None:
    from self_healing_cicd.adapters.jenkins import JenkinsAdapterError

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"lastBuild": {"number": 1, "building": False}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = JenkinsAdapter(settings_with_jenkins_credentials(), client=client)
        with pytest.raises(JenkinsAdapterError, match="invalid build data"):
            adapter.get_latest_build("route-eta-service")