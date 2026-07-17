"""Health-check endpoints."""

from fastapi import APIRouter

from app.api.schemas import HealthResponseSchema

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponseSchema, summary="Health check")
async def health_check() -> HealthResponseSchema:
    return HealthResponseSchema(status="ok")
