"""Request shapes for signup."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.schemas.common import Email, ShortText

# SecretStr prints as ******, so a password cannot end up in a log by mistake.
NewPassword = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ShortText
    email: Email
    password: NewPassword
