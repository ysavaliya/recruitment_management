"""Reads app settings from environment variables and the .env file."""

from typing import Annotated

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Zero or less would block everyone.
PositiveNumber = Annotated[int, Field(ge=1)]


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

    max_failed_logins: PositiveNumber = 5
    login_block_minutes: PositiveNumber = 15

    # Each limit is for one IP address, except the last one, which is for one logged-in user.
    login_limit_per_minute: PositiveNumber = 10
    signup_limit_per_hour: PositiveNumber = 5
    refresh_limit_per_minute: PositiveNumber = 30
    apply_limit_per_hour: PositiveNumber = 10
    public_jobs_limit_per_minute: PositiveNumber = 60
    user_limit_per_minute: PositiveNumber = 120


settings = Settings()
