from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_secret_key: str = "changeme"
    app_debug: bool = False

    database_url: str = (
        "mysql+pymysql://survey_user:survey_pass@localhost:3306/survey_db"
    )

    jwt_secret_key: str = "changeme"
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    seed_admin_email: str | None = None
    seed_admin_password: str | None = None
    seed_admin_full_name: str = "Platform Administrator"

    identifier_hash_secret: str = "changeme"
    tvet_prime_api_base_url: str | None = None
    tvet_prime_survey_integration_token: SecretStr | None = None
    tvet_prime_department_cache_hours: int = Field(default=24, ge=1, le=168)
    analytics_min_group_size: int = Field(default=1, ge=1, le=100)
    export_min_cohort_size: int = Field(default=5, ge=1, le=100)
    admin_login_rate_limit: int = Field(default=10, ge=1, le=100)
    admin_login_rate_window_seconds: int = Field(default=900, ge=60, le=86_400)
    allowed_origins: str = "http://localhost:3000"
    survey_public_base_url: str = "http://localhost:3000"
    trusted_proxy_networks: str = ""

    model_config = SettingsConfigDict(
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]

    @property
    def auth_cookie_secure(self) -> bool:
        return self.app_env.lower() in {"production", "staging"}

    @property
    def proxy_networks(self) -> list[str]:
        return [value.strip() for value in self.trusted_proxy_networks.split(",") if value.strip()]

    @property
    def tvet_prime_integration_configured(self) -> bool:
        return bool(
            self.tvet_prime_api_base_url
            and self.tvet_prime_survey_integration_token
            and self.tvet_prime_survey_integration_token.get_secret_value().strip()
        )

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if self.app_env.lower() not in {"production", "staging"}:
            return self
        secrets_to_check = {
            "APP_SECRET_KEY": self.app_secret_key,
            "JWT_SECRET_KEY": self.jwt_secret_key,
            "IDENTIFIER_HASH_SECRET": self.identifier_hash_secret,
        }
        invalid = [
            name
            for name, value in secrets_to_check.items()
            if len(value) < 32 or value.lower() == "changeme" or value.startswith("replace_with")
        ]
        if invalid:
            raise ValueError(
                f"Secure production values are required for: {', '.join(invalid)}")
        return self


settings = Settings()
