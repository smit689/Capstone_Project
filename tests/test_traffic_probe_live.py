from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from threading import Thread

import httpx
import pytest

from self_healing_cicd.adapters.traffic import TrafficHealthAdapter
from self_healing_cicd.preconditions import traffic_service_is_healthy
from self_healing_cicd.settings import Settings
from traffic_api.app import TrafficHandler


@pytest.fixture
def demo_url() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), TrafficHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


@pytest.mark.parametrize(("mode", "expected"), [("healthy", True), ("broken", False)])
def test_probe_against_real_demo_service(demo_url, monkeypatch, mode, expected) -> None:
    monkeypatch.setattr(TrafficHandler, "mode", mode)
    settings = Settings(_env_file=None, traffic_api_url=demo_url)
    with httpx.Client(timeout=5, trust_env=False) as client:
        adapter = TrafficHealthAdapter(settings, client=client)
        assert traffic_service_is_healthy(adapter) is expected