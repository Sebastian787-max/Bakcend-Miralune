"""Liveness probe for the hosting platform."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    """Report that the process is up, without contacting any provider."""
    return {"status": "ok"}
