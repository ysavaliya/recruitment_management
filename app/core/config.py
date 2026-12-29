"""Reads app settings from environment variables and the .env file."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str
    database_url: str
    # Only the tests need this, so the app can start without it.
    test_database_url: str | None = None


settings = Settings()
