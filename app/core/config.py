"""Reads app settings from environment variables and the .env file."""

from typing import Annotated

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # A wrong setting stops the app with an error, and that error must not print secrets.
        hide_input_in_errors=True,
    )

    app_name: str
    database_url: str
    # Only the tests need this, so the app can start without it.
    test_database_url: str | None = None

    jwt_secret_key: Annotated[SecretStr, Field(min_length=32)]
    access_token_minutes: int = 15
    refresh_token_days: int = 7


settings = Settings()
