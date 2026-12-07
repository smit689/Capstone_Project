import httpx
import pytest

from self_healing_cicd.adapters.traffic import TrafficHealthAdapter, TrafficHealthError
from self_healing_cicd.settings import Settings


def settings() -> Settings:
    return Settings(_env_file=None, traffic_api_url="http://example.test")


def test_healthy_demo_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/traffic"
        return httpx.Response(200, json={"segment": "demo-road", "speed_kmh": 42})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert TrafficHealthAdapter(settings(), client=client).is_healthy() is True


def test_server_error_is_not_healthy() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert TrafficHealthAdapter(settings(), client=client).is_healthy() is False


@pytest.mark.parametrize("payload", [
    {},
    {"segment": "demo-road", "speed_kmh": True},
    {"segment": "demo-road", "speed_kmh": 10**400},
])
def test_invalid_success_response_is_rejected(payload) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(TrafficHealthError, match="invalid data"),
    ):
        TrafficHealthAdapter(settings(), client=client).is_healthy()


def test_unreachable_service_is_reported() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("unavailable", request=request)

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(TrafficHealthError, match="request failed"),
    ):
        TrafficHealthAdapter(settings(), client=client).is_healthy()