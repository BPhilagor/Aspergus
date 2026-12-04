"""Health endpoint used by Docker healthchecks."""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class HealthOut(BaseModel):
    """Health status of the backend."""

    status: str


@router.get("/health")
def health() -> HealthOut:
    """Report that the process is up and serving requests."""
    return HealthOut(status="ok")
