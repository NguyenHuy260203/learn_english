from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEV_SECRET_KEY = "dev-insecure-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://ielts:ielts@localhost:55432/ielts"
    SYNC_DATABASE_URL: str = "postgresql+psycopg://ielts:ielts@localhost:55432/ielts"
    TEST_DATABASE_URL: str = "postgresql+asyncpg://ielts:ielts@localhost:55432/ielts_test"
    SECRET_KEY: str = DEV_SECRET_KEY
    SESSION_HTTPS_ONLY: bool = False
    SESSION_MAX_AGE: int = 604800  # 7 days, seconds
    TZ: str = "Asia/Ho_Chi_Minh"
    AUTH_RATELIMIT_MAX: int = 10
    AUTH_RATELIMIT_WINDOW_SEC: int = 60
    # Comma-separated peers whose X-Forwarded-For is trusted (or "*"). Empty disables.
    TRUSTED_PROXY_HOSTS: str = "127.0.0.1"
    # Comma-separated origins allowed to call this API cross-origin (CORS).
    # Empty (default) disables CORS: the SPA talks to the API same-origin via the
    # nginx /api proxy. Set it (e.g. "https://example.com,https://www.example.com")
    # whenever the page origin can differ from the API origin, otherwise browsers
    # block cross-origin JSON calls after a failed preflight (OPTIONS -> 405).
    CORS_ALLOWED_ORIGINS: str = ""
    NEW_PER_DAY: dict[str, int] = {"chill": 5, "standard": 10, "hardcore": 20}
    POINTS_PER_NEW_CARD: int = 10
    POINTS_DAILY_BONUS: int = 10
    GOAL_COMPLETION_BONUS: int = 50
    STREAK_STEP: float = 0.1
    STREAK_CAP: float = 2.0

    @model_validator(mode="after")
    def _fail_closed_on_default_secret(self):
        if self.SESSION_HTTPS_ONLY and self.SECRET_KEY == DEV_SECRET_KEY:
            raise ValueError(
                "SECRET_KEY must be set to a non-default value when SESSION_HTTPS_ONLY is true"
            )
        return self


settings = Settings()
