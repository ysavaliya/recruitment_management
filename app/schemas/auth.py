"""Request and response shapes for signup, login and passwords."""

from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr, model_validator

from app.schemas.common import Email, ShortText


def check_unicode(value: SecretStr) -> SecretStr:
    """Reject broken Unicode, because it cannot be hashed. Normal text fields already do this."""
    try:
        value.get_secret_value().encode()
    except UnicodeEncodeError:
        raise ValueError("The value has invalid characters.") from None
    return value


# SecretStr prints as ******, so a password cannot end up in a log by mistake.
SecretText = Annotated[SecretStr, AfterValidator(check_unicode)]
NewPassword = Annotated[SecretText, Field(min_length=12, max_length=128)]
# No minimum here, so the error does not explain our rules to someone guessing.
CurrentPassword = Annotated[SecretText, Field(max_length=128)]


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortText
    email: Email
    password: NewPassword


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: CurrentPassword


class RefreshTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: Annotated[SecretText, Field(max_length=200)]


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: CurrentPassword
    new_password: NewPassword

    @model_validator(mode="after")
    def require_different_password(self) -> Self:
        if self.new_password == self.current_password:
            raise ValueError("The new password must be different from the current one.")
        return self


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    # Seconds until the access token expires.
    expires_in: int
