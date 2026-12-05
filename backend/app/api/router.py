"""Aggregates every API router under the `/api` prefix."""

from typing import Final

from fastapi import APIRouter

from app.api import (
    assistant,
    auth,
    classes,
    documents,
    feedback,
    generation,
    health,
    remediation,
    sessions,
    solving,
    stats,
    translation,
)

API_PREFIX: Final[str] = "/api"

api_router = APIRouter(prefix=API_PREFIX)
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(classes.router)
api_router.include_router(sessions.router)
api_router.include_router(solving.router)
api_router.include_router(documents.router)
api_router.include_router(assistant.router)
api_router.include_router(generation.router)
api_router.include_router(stats.router)
api_router.include_router(remediation.router)
api_router.include_router(feedback.router)
api_router.include_router(translation.router)
