import httpx
import pytest
from pydantic import SecretStr

from self_healing_cicd.adapters.argocd import (
    ArgoApplication,
    ArgoCDAdapter,
    ArgoCDAdapterError,
    ArgoCDAuthenticationError,
    ArgoCDConfigurationError,
)
from self_healing_cicd.incidents import argocd_incidents
from self_healing_cicd.settings import Settings


def settings(url: str = "https://argocd.example.test") -> Settings:
    return Settings(
        _env_file=None,
        argocd_url=url,
        argocd_token=SecretStr("fictional-argocd-token"),
    )


def application(name: str, health: str, sync: str) -> dict:
    return {
        "metadata": {"name": name},
        "status": {"health": {"status": health}, "sync": {"status": sync}},
    }


def test_reads_application_health_with_bearer_auth() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/applications"
        assert request.headers["Authorization"] == "Bearer fictional-argocd-token"
        return httpx.Response(
            200,
            json={"items": [application("healthy-app", "Healthy", "Synced")]},
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = ArgoCDAdapter(settings(), client=client)
        assert adapter.get_applications() == [
            ArgoApplication("healthy-app", "Healthy", "Synced")
        ]


def test_unhealthy_or_out_of_sync_applications_become_incidents() -> None:
    apps = [
        ArgoApplication("healthy-app", "Healthy", "Synced"),
        ArgoApplication("degraded-app", "Degraded", "OutOfSync"),
    ]

    incidents = argocd_incidents(apps)

    assert len(incidents) == 1
    assert incidents[0].source == "argo_cd"
    assert incidents[0].external_id == "degraded-app"
    assert "health=Degraded, sync=OutOfSync" in incidents[0].summary


@pytest.mark.parametrize(
    "url",
    [
        "http://argocd.example.test",
        "https://user:pass@argocd.example.test",
        "https://argocd.example.test/path",
        "https://argocd.example.test/?token=secret",
    ],
)
def test_rejects_unsafe_or_ambiguous_urls(url: str) -> None:
    with pytest.raises(ArgoCDConfigurationError):
        ArgoCDAdapter(settings(url))


def test_missing_token_is_rejected() -> None:
    config = Settings(_env_file=None, argocd_url="https://argocd.example.test")
    with pytest.raises(ArgoCDConfigurationError, match="SHCICD_ARGOCD_TOKEN"):
        ArgoCDAdapter(config)


def test_authentication_and_malformed_responses_fail_explicitly() -> None:
    unauthorized = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(401))
    )
    with pytest.raises(ArgoCDAuthenticationError):
        ArgoCDAdapter(settings(), client=unauthorized).get_applications()

    malformed = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"items": [{}]}))
    )
    with pytest.raises(ArgoCDAdapterError, match="invalid application status"):
        ArgoCDAdapter(settings(), client=malformed).get_applications()
