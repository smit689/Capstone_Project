from unittest.mock import Mock

import pytest

from self_healing_cicd.adapters.traffic import TrafficHealthAdapter, TrafficHealthError
from self_healing_cicd.policy import PreconditionUnavailable
from self_healing_cicd.preconditions import traffic_service_is_healthy


@pytest.mark.parametrize("healthy", [True, False])
def test_reports_observed_traffic_health(healthy: bool) -> None:
    adapter = Mock(spec=TrafficHealthAdapter)
    adapter.is_healthy.return_value = healthy

    assert traffic_service_is_healthy(adapter) is healthy


def test_unreachable_traffic_service_fails_closed() -> None:
    adapter = Mock(spec=TrafficHealthAdapter)
    adapter.is_healthy.side_effect = TrafficHealthError("unavailable")

    with pytest.raises(PreconditionUnavailable):
        traffic_service_is_healthy(adapter)