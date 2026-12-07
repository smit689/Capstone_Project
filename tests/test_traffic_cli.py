import pytest
from typer.testing import CliRunner

from self_healing_cicd import cli
from self_healing_cicd.adapters.traffic import TrafficHealthError


@pytest.mark.parametrize(
    ("healthy", "expected_code", "message"),
    [(True, 0, "Traffic service: healthy"), (False, 1, "Traffic service: unhealthy")],
)
def test_traffic_health_exit_code(monkeypatch, healthy, expected_code, message) -> None:
    closed = []

    class FakeAdapter:
        def __init__(self, settings):
            pass

        def is_healthy(self):
            return healthy

        def close(self):
            closed.append(True)

    monkeypatch.setattr(cli, "Settings", lambda: object())
    monkeypatch.setattr(cli, "TrafficHealthAdapter", FakeAdapter)
    result = CliRunner().invoke(cli.app, ["traffic-health"])

    assert result.exit_code == expected_code
    assert message in result.output
    assert closed == [True]


def test_traffic_health_reports_missing_configuration(monkeypatch) -> None:
    class UnconfiguredAdapter:
        def __init__(self, settings):
            raise TrafficHealthError("target not configured")

    monkeypatch.setattr(cli, "Settings", lambda: object())
    monkeypatch.setattr(cli, "TrafficHealthAdapter", UnconfiguredAdapter)
    result = CliRunner().invoke(cli.app, ["traffic-health"])

    assert result.exit_code == 1
    assert "target not configured" in result.output