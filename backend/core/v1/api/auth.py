from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session as OrmSession

from backend.config.v1.settings import Settings
from backend.core.v1.api.dependencies import (
    SESSION_COOKIE_NAME,
    get_auth_clock,
    get_current_principal,
    get_db,
    get_settings,
)
from backend.core.v1.services.auth_service import (
    AuthenticatedPrincipal,
    AuthenticationError,
    AuthFieldError,
    DuplicateEmailError,
    authenticate_and_create_session,
    invalidate_session,
    register_account,
)
from backend.model.api.v1.schemas import (
    AuthCredentialsRequest,
    SessionResponse,
    SignInResponse,
    SignOutResponse,
    SignUpResponse,
)
from backend.utils.v1.clocks import AuthClock

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/signup",
    response_model=SignUpResponse,
    status_code=status.HTTP_201_CREATED,
)
def signup(
    payload: AuthCredentialsRequest,
    db: Annotated[OrmSession, Depends(get_db)],
) -> SignUpResponse | JSONResponse:
    try:
        account = register_account(
            db,
            email=payload.email,
            password=payload.password,
        )
    except AuthFieldError as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": exc.detail, "field": exc.field},
        )
    except DuplicateEmailError as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": exc.detail, "field": exc.field},
        )
    return SignUpResponse(account_id=account.account_id, email=account.email)


@router.post("/signin", response_model=SignInResponse)
def signin(
    payload: AuthCredentialsRequest,
    response: Response,
    db: Annotated[OrmSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    auth_clock: Annotated[AuthClock, Depends(get_auth_clock)],
) -> SignInResponse | JSONResponse:
    try:
        account, session_record, access_token = authenticate_and_create_session(
            db,
            email=payload.email,
            password=payload.password,
            jwt_secret=settings.jwt_secret,
            session_ttl_seconds=settings.session_ttl_seconds,
            auth_clock=auth_clock,
        )
    except AuthFieldError as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": exc.detail, "field": exc.field},
        )
    except AuthenticationError as exc:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": exc.detail},
        )

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=access_token,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return SignInResponse(
        account_id=account.account_id,
        email=account.email,
        session_id=session_record.session_id,
        expires_at=session_record.expires_at,
        access_token=access_token,
    )


@router.post("/signout", response_model=SignOutResponse)
def signout(
    response: Response,
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    db: Annotated[OrmSession, Depends(get_db)],
    auth_clock: Annotated[AuthClock, Depends(get_auth_clock)],
) -> SignOutResponse:
    invalidate_session(db, session_record=principal.session, auth_clock=auth_clock)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return SignOutResponse(signed_out=True)


@router.get("/session", response_model=SessionResponse)
def get_session(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
) -> SessionResponse:
    return SessionResponse(
        account_id=principal.account.account_id,
        email=principal.account.email,
        session_id=principal.session.session_id,
        expires_at=principal.session.expires_at,
    )
