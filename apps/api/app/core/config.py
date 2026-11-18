from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_DEFAULT = "change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Imarah.Tech API"
    environment: str = "local"  # local | test | production
    # In-process background jobs (CV end-of-day close, notification scans); 0 disables
    # (then call the /internal/jobs/* endpoints from a cron instead).
    background_jobs_interval_minutes: int = 15
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"

    # Database
    database_url: str = "postgresql+psycopg://imarah:imarah@localhost:5432/imarah"
    database_url_direct: str | None = None  # used by migrations when app uses a pooler

    # Auth
    jwt_secret: str = _INSECURE_DEFAULT
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7
    refresh_cookie_name: str = "imarah_refresh"
    refresh_cookie_path: str = "/api/v1/auth"
    cookie_secure: bool = False
    cors_origins: list[str] = []

    # CV device API keys
    api_key_pepper: str = _INSECURE_DEFAULT

    # Object storage (S3-compatible: RustFS locally, Supabase Storage hosted)
    s3_endpoint_url: str | None = "http://localhost:9000"
    s3_public_endpoint_url: str | None = None  # endpoint browsers use for presigned URLs
    s3_region: str = "us-east-1"
    s3_bucket: str = "imarah"
    s3_access_key: str = "imarahdev"
    s3_secret_key: str = "imarahdev-secret"
    presigned_url_ttl_seconds: int = 300

    # Uploads
    max_image_bytes: int = 5 * 1024 * 1024
    max_document_bytes: int = 10 * 1024 * 1024
    image_max_dimension: int = 1600
    thumbnail_dimension: int = 320

    # Abuse protection (in-process limiter, see app/core/ratelimit.py)
    rate_limit_enabled: bool = True

    # Jobs (cron endpoints /internal/jobs/*)
    internal_jobs_secret: str = _INSECURE_DEFAULT

    # Seed
    superadmin_email: str | None = None
    superadmin_password: str | None = None

    @field_validator("database_url", "database_url_direct")
    @classmethod
    def _normalise_driver(cls, v: str | None) -> str | None:
        # Supabase / Render give "postgres://" or "postgresql://" URLs; force psycopg v3 driver.
        if v is None:
            return v
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix) :]
        return v

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def assert_safe_for_production(self) -> None:
        if not self.is_production:
            return
        insecure = [
            name
            for name in ("jwt_secret", "api_key_pepper", "internal_jobs_secret")
            if getattr(self, name) == _INSECURE_DEFAULT
        ]
        if insecure:
            raise RuntimeError(f"Insecure default secrets in production: {', '.join(insecure)}")
        if len(self.jwt_secret.encode()) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 bytes (HS256)")
        if not self.cookie_secure:
            raise RuntimeError("COOKIE_SECURE must be true in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
