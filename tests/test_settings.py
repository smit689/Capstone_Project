import pytest
from pydantic import SecretStr

from self_healing_cicd.settings import ModelConfigurationError, Settings


def test_missing_model_configuration_is_rejected() -> None:
    settings = Settings(_env_file=None)

    with pytest.raises(ModelConfigurationError, match="SHCICD_MODEL_PROVIDER"):
        settings.ensure_model_configured()


def test_openai_configuration_is_accepted() -> None:
    settings = Settings(
        _env_file=None,
        model_provider="openai",
        model_api_key=SecretStr("test-only-key"),
        model_name="test-model",
    )

    settings.ensure_model_configured()


def test_azure_and_compatible_providers_require_endpoint() -> None:
    for provider in ("azure_openai", "openai_compatible"):
        settings = Settings(
            _env_file=None,
            model_provider=provider,
            model_api_key=SecretStr("test-only-key"),
            model_name="test-model",
        )

        with pytest.raises(ModelConfigurationError, match="SHCICD_MODEL_BASE_URL"):
            settings.ensure_model_configured()


def test_secret_value_is_masked_in_repr() -> None:
    settings = Settings(
        _env_file=None,
        model_provider="openai",
        model_api_key=SecretStr("test-only-key"),
        model_name="test-model",
    )

    assert "test-only-key" not in repr(settings.model_api_key)