"""Signup endpoint."""

from fastapi import APIRouter, status

from app.core.database import DbSession
from app.schemas.auth import SignupRequest
from app.schemas.common import MessageResponse
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/signup", status_code=status.HTTP_202_ACCEPTED)
def sign_up(data: SignupRequest, db: DbSession) -> MessageResponse:
    user_service.sign_up(db, data)
    return MessageResponse(message="Request received. An admin must approve it before you log in.")
