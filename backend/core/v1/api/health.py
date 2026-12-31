from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.core.v1.api.dependencies import get_business_clock
from backend.model.api.v1.schemas import HealthResponse
from backend.utils.v1.clocks import BusinessClock

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(
    business_clock: Annotated[BusinessClock, Depends(get_business_clock)],
) -> HealthResponse:
    return HealthResponse(status="ok", server_time_utc=business_clock.now_iso())
