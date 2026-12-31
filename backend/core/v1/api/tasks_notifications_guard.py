from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.core.v1.api.dependencies import (
    get_business_clock,
    get_current_principal,
)
from backend.core.v1.services.auth_service import AuthenticatedPrincipal
from backend.model.api.v1.schemas import (
    NotificationListResponse,
    TaskListResponse,
    UnreadCountResponse,
)
from backend.utils.v1.clocks import BusinessClock

router = APIRouter(prefix="/api", tags=["tasks-notifications-guard"])


@router.get("/tasks", response_model=TaskListResponse)
def list_tasks_shell(
    _principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    business_clock: Annotated[BusinessClock, Depends(get_business_clock)],
) -> TaskListResponse:
    return TaskListResponse(tasks=[], server_time_utc=business_clock.now_iso())


@router.get("/notifications", response_model=NotificationListResponse)
def list_notifications_shell(
    _principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> NotificationListResponse:
    return NotificationListResponse(notifications=[], unread_count=0)


@router.get("/notifications/unread-count", response_model=UnreadCountResponse)
def unread_count_shell(
    _principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> UnreadCountResponse:
    return UnreadCountResponse(unread_count=0)
