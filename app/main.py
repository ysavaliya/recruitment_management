"""Creates the FastAPI app and connects the routers."""

from fastapi import FastAPI

from app.core.config import settings
from app.routers import health

app = FastAPI(title=settings.app_name)

app.include_router(health.router)
