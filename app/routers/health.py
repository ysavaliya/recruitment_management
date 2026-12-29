"""Health check endpoint."""

from fastapi import APIRouter

router = APIRouter(tags=["Health"])


@router.get("/health")
def check_health() -> dict[str, str]:
    return {"status": "ok"}
