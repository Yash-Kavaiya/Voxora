"""Application configuration via environment variables."""
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration loaded from environment. No defaults for secrets."""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./voxora_dev.db",
        validation_alias="DATABASE_URL",
    )
    database_echo: bool = Field(default=False, validation_alias="DATABASE_ECHO")

    # Redis
    redis_url: str = Field(default="redis://localhost:6379", validation_alias="REDIS_URL")

    # Vobiz (Telephony)
    vobiz_account_sid: str = Field(default="", validation_alias="VOBIZ_ACCOUNT_SID")
    vobiz_auth_token: str = Field(default="", validation_alias="VOBIZ_AUTH_TOKEN")
    vobiz_from_number: str = Field(default="", validation_alias="VOBIZ_FROM_NUMBER")
    vobiz_api_base: str = Field(default="https://api.vobiz.in/v1", validation_alias="VOBIZ_API_BASE")
    vobiz_webhook_base_url: str = Field(
        default="http://localhost:8000",
        validation_alias="VOBIZ_WEBHOOK_BASE_URL",
    )

    # Agent Runtimes
    vapi_api_key: str = Field(default="", validation_alias="VAPI_API_KEY")
    vapi_api_base: str = Field(default="https://api.vapi.ai", validation_alias="VAPI_API_BASE")
    retell_api_key: str = Field(default="", validation_alias="RETELL_API_KEY")
    retell_api_base: str = Field(default="https://api.retellai.com", validation_alias="RETELL_API_BASE")
    bolna_api_key: str = Field(default="", validation_alias="BOLNA_API_KEY")
    bolna_api_base: str = Field(default="https://api.bolna.dev", validation_alias="BOLNA_API_BASE")

    # Storage
    gcs_bucket: str = Field(default="voxora-recordings", validation_alias="GCS_BUCKET")
    gcs_credentials_json: str = Field(default="", validation_alias="GCS_CREDENTIALS_JSON")

    # Observability
    sentry_dsn: str = Field(default="", validation_alias="SENTRY_DSN")
    otel_exporter_otlp_endpoint: str = Field(
        default="http://localhost:4317",
        validation_alias="OTEL_EXPORTER_OTLP_ENDPOINT",
    )
    otel_service_name: str = Field(default="voxora-backend", validation_alias="OTEL_SERVICE_NAME")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    # Security
    secret_key: str = Field(default="change-me-in-production", validation_alias="SECRET_KEY")

    # Runtime selection (after spike)
    active_runtime: str = Field(default="vapi", validation_alias="ACTIVE_RUNTIME")


settings = Settings()
