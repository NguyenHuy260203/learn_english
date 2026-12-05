from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://ielts:ielts@localhost:55432/ielts"
    SYNC_DATABASE_URL: str = "postgresql+psycopg://ielts:ielts@localhost:55432/ielts"
    TEST_DATABASE_URL: str = "postgresql+asyncpg://ielts:ielts@localhost:55432/ielts_test"
    SECRET_KEY: str = "dev-insecure-change-me"
    SESSION_HTTPS_ONLY: bool = False
    TZ: str = "Asia/Ho_Chi_Minh"
    NEW_PER_DAY: dict[str, int] = {"chill": 5, "standard": 10, "hardcore": 20}


settings = Settings()
