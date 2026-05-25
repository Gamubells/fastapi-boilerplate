import json

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "FastAPI Boilerplate"
    ENVIRONMENT: str = "development"
    API_V1_PREFIX: str = "/api/v1"

    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    DATABASE_URL: str

    SECRET_KEY: str = Field(..., min_length=32)
    JWT_SECRET_KEY: str | None = Field(None, min_length=32)
    JWT_SECRET_KEYS: str | None = Field(
        None,
        description='JSON object for JWT key rotation: {"kid": "secret"}',
    )
    JWT_KEY_ID: str = "default"
    ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "fastapi-boilerplate-api"
    JWT_AUDIENCE: str = "fastapi-boilerplate-client"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    TOKEN_CLEANUP_INTERVAL_SECONDS: int = Field(default=3600, ge=60)

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"
    SENTRY_DSN: str | None = None
    SENTRY_TRACES_SAMPLE_RATE: float = Field(default=0.0, ge=0.0, le=1.0)
    SENTRY_PROFILES_SAMPLE_RATE: float = Field(default=0.0, ge=0.0, le=1.0)

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in {"prod", "production"}

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must start with postgresql+asyncpg://")
        return value

    @field_validator("ALGORITHM")
    @classmethod
    def validate_algorithm(cls, value: str) -> str:
        if value != "HS256":
            raise ValueError("Only HS256 is configured by default")
        return value

    @field_validator("SECRET_KEY", "JWT_SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str | None) -> str | None:
        if value is None:
            return value

        weak_values = {"secret", "password", "changeme", "mysecretkey", "supersecret"}
        if any(weak in value.lower() for weak in weak_values):
            raise ValueError("Secret key is too predictable")

        return value

    @model_validator(mode="after")
    def validate_security_settings(self):
        key_ring = self.jwt_key_ring
        if self.JWT_KEY_ID not in key_ring:
            raise ValueError("JWT_KEY_ID must exist in JWT_SECRET_KEYS")

        for kid, secret in key_ring.items():
            if len(secret) < 32:
                raise ValueError(f"JWT secret for kid='{kid}' is shorter than 32 chars")
            self.validate_secret_key(secret)

        if self.is_production:
            if any(
                origin.startswith(("http://localhost", "http://127.0.0.1"))
                for origin in self.cors_origins_list
            ):
                raise ValueError("CORS_ORIGINS must not contain localhost in production")

        return self

    @property
    def jwt_key_ring(self) -> dict[str, str]:
        if self.JWT_SECRET_KEYS:
            try:
                parsed = json.loads(self.JWT_SECRET_KEYS)
            except json.JSONDecodeError as exc:
                raise ValueError("JWT_SECRET_KEYS must be a valid JSON object") from exc

            if not isinstance(parsed, dict) or not parsed:
                raise ValueError("JWT_SECRET_KEYS must be a non-empty JSON object")

            return {str(kid): str(secret) for kid, secret in parsed.items()}

        return {self.JWT_KEY_ID: self.JWT_SECRET_KEY or self.SECRET_KEY}

    @property
    def jwt_signing_key(self) -> str:
        return self.jwt_key_ring[self.JWT_KEY_ID]

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
