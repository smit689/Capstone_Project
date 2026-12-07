from __future__ import annotations

from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ModelProvider = Literal["openai", "anthropic", "azure_openai", "openai_compatible"]


class ModelConfigurationError(ValueError):
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SHCICD_",
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    model_provider: ModelProvider | None = None
    model_api_key: SecretStr | None = None
    model_name: str | None = None
    model_base_url: str | None = None

    github_repo: str | None = None
    github_token: SecretStr | None = None

    jenkins_url: str = "http://127.0.0.1:8080"
    jenkins_username: str | None = None
    jenkins_token: SecretStr | None = None

    argocd_url: str | None = None
    argocd_token: SecretStr | None = None

    airflow_url: str = "http://127.0.0.1:8082"
    airflow_username: str | None = None
    airflow_password: SecretStr | None = None

    traffic_api_url: str | None = None

    def ensure_model_configured(self) -> None:
        missing: list[str] = []
        if self.model_provider is None:
            missing.append("SHCICD_MODEL_PROVIDER")
        if self.model_api_key is None:
            missing.append("SHCICD_MODEL_API_KEY")
        if self.model_name is None:
            missing.append("SHCICD_MODEL_NAME")
        if (
            self.model_provider in {"azure_openai", "openai_compatible"}
            and self.model_base_url is None
        ):
            missing.append("SHCICD_MODEL_BASE_URL")
        if missing:
            raise ModelConfigurationError(
                "No usable model configuration; set: " + ", ".join(missing)
            )