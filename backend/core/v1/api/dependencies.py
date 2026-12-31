from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session as OrmSession

from backend.config.v1.settings import Settings
from backend.core.v1.services.auth_service import (
    AuthenticatedPrincipal,
    AuthenticationError,
    verify_session_token,
)
from backend.utils.v1.clocks import AuthClock, BusinessClock

SESSION_COOKIE_NAME = "session_token"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_auth_clock(request: Request) -> AuthClock:
    return request.app.state.auth_clock  # type: ignore[no-any-return]


def get_business_clock(request: Request) -> BusinessClock:
    return request.app.state.business_clock  # type: ignore[no-any-return]


def get_db(request: Request) -> Generator[OrmSession]:
    session_factory = request.app.state.session_factory
    db: OrmSession = session_factory()
    try:
        yield db
    finally:
        db.close()


def _extract_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        bearer = auth_header[7:].strip()
        if bearer:
            return bearer
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    return None


def get_current_principal(
    request: Request,
    db: Annotated[OrmSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    auth_clock: Annotated[AuthClock, Depends(get_auth_clock)],
) -> AuthenticatedPrincipal:
    token = _extract_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        return verify_session_token(
            db,
            token=token,
            jwt_secret=settings.jwt_secret,
            auth_clock=auth_clock,
        )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=exc.detail,
        ) from exc
