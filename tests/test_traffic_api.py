from http.server import ThreadingHTTPServer
from threading import Thread

import httpx
import pytest

from traffic_api.app import TrafficHandler


@pytest.fixture
def api_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), TrafficHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_healthy_service_returns_fictional_traffic(api_url, monkeypatch) -> None:
    monkeypatch.setattr(TrafficHandler, "mode", "healthy")
    with httpx.Client(timeout=5, trust_env=False) as client:
        assert client.get(f"{api_url}/healthz").status_code == 200
        response = client.get(f"{api_url}/traffic")
        assert response.status_code == 200
        assert response.json()["segment"] == "demo-road"
        assert client.get(f"{api_url}/missing").status_code == 404


def test_broken_service_returns_500_but_remains_alive(api_url, monkeypatch) -> None:
    monkeypatch.setattr(TrafficHandler, "mode", "broken")
    with httpx.Client(timeout=5, trust_env=False) as client:
        assert client.get(f"{api_url}/healthz").status_code == 200
        response = client.get(f"{api_url}/traffic")
        assert response.status_code == 500
        assert response.json()["error"] == "simulated demo outage"