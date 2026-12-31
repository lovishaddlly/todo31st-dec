from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from backend.core.v1.api.dependencies import get_current_principal
from backend.core.v1.services.auth_service import AuthenticatedPrincipal
from backend.model.api.v1.schemas import (
    NotificationListResponse,
    UnreadCountResponse,
)

router = APIRouter(prefix="/api", tags=["notifications-guard"])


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
