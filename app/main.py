"""Creates the FastAPI app and connects the routers and error handlers."""

from fastapi import FastAPI

from app.core.config import settings
from app.core.errors import register_error_handlers
from app.routers import applications, auth, candidates, health, interviews, jobs, users
from app.schemas.common import ErrorResponse

app = FastAPI(
    title=settings.app_name,
    # Shows our error shape in /docs instead of FastAPI's own.
    responses={"default": {"model": ErrorResponse, "description": "Error"}},
)

register_error_handlers(app)

app.include_router(health.router)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(jobs.router, prefix="/api/v1")
app.include_router(candidates.router, prefix="/api/v1")
app.include_router(applications.router, prefix="/api/v1")
app.include_router(interviews.router, prefix="/api/v1")
