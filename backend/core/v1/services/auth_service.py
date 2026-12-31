from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from email_validator import EmailNotValidError, validate_email
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as OrmSession

from backend.model.database.v1.models import Account, Session
from backend.utils.v1.clocks import AuthClock, format_utc_iso, parse_utc_iso

password_hasher = PasswordHash.recommended()


class AuthFieldError(Exception):
    def __init__(self, detail: str, field: str) -> None:
        super().__init__(detail)
        self.detail = detail
        self.field = field


class DuplicateEmailError(Exception):
    def __init__(self, detail: str = "Email is already registered") -> None:
        super().__init__(detail)
        self.detail = detail
        self.field = "email"


class AuthenticationError(Exception):
    def __init__(self, detail: str = "Authentication required") -> None:
        super().__init__(detail)
        self.detail = detail


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    account: Account
    session: Session


def normalize_and_validate_email(raw_email: str) -> str:
    trimmed = raw_email.strip()
    if not trimmed:
        raise AuthFieldError("Email is required", "email")
    try:
        result = validate_email(
            trimmed,
            check_deliverability=False,
            test_environment=True,
        )
    except EmailNotValidError as exc:
        raise AuthFieldError("Enter a valid email address", "email") from exc
    return result.normalized.lower()


def register_account(
    db: OrmSession,
    *,
    email: str,
    password: str,
) -> Account:
    normalized_email = normalize_and_validate_email(email)
    if not password or not password.strip():
        raise AuthFieldError("Password is required", "password")

    existing = db.execute(
        select(Account).where(Account.email == normalized_email)
    ).scalar_one_or_none()
    if existing is not None:
        raise DuplicateEmailError()

    account = Account(
        account_id=str(uuid.uuid4()),
        email=normalized_email,
        password_hash=password_hasher.hash(password),
    )
    db.add(account)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateEmailError() from exc
    db.refresh(account)
    return account


def authenticate_and_create_session(
    db: OrmSession,
    *,
    email: str,
    password: str,
    jwt_secret: str,
    session_ttl_seconds: int,
    auth_clock: AuthClock,
) -> tuple[Account, Session, str]:
    normalized_email = normalize_and_validate_email(email)
    if not password:
        raise AuthFieldError("Password is required", "password")

    account = db.execute(
        select(Account).where(Account.email == normalized_email)
    ).scalar_one_or_none()
    if account is None or not password_hasher.verify(password, account.password_hash):
        raise AuthenticationError("Invalid email or password")

    session_id = str(uuid.uuid4())
    session_now = auth_clock.now()
    expires_at_dt = session_now + timedelta(seconds=session_ttl_seconds)
    expires_at_iso = format_utc_iso(expires_at_dt)

    session_record = Session(
        session_id=session_id,
        account_id=account.account_id,
        expires_at=expires_at_iso,
        invalidated_at=None,
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)

    real_now = datetime.now(UTC)
    token_payload = {
        "sub": account.account_id,
        "sid": session_id,
        "iat": int(real_now.timestamp()),
        "nbf": int(real_now.timestamp()),
        "exp": int((real_now + timedelta(seconds=session_ttl_seconds)).timestamp()),
    }
    access_token = jwt.encode(token_payload, jwt_secret, algorithm="HS256")
    return account, session_record, access_token


def verify_session_token(
    db: OrmSession,
    *,
    token: str,
    jwt_secret: str,
    auth_clock: AuthClock,
) -> AuthenticatedPrincipal:
    if not token:
        raise AuthenticationError("Authentication required")
    try:
        payload = jwt.decode(token, jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid or expired session") from exc

    account_id = payload.get("sub")
    session_id = payload.get("sid")
    if not isinstance(account_id, str) or not isinstance(session_id, str):
        raise AuthenticationError("Invalid session token")

    session_record = db.execute(
        select(Session).where(
            Session.session_id == session_id,
            Session.account_id == account_id,
        )
    ).scalar_one_or_none()
    if session_record is None:
        raise AuthenticationError("Session not found")
    if session_record.invalidated_at is not None:
        raise AuthenticationError("Session has been signed out")

    expires_at_dt = parse_utc_iso(session_record.expires_at)
    if auth_clock.now() >= expires_at_dt:
        raise AuthenticationError("Session has expired")

    account = db.execute(
        select(Account).where(Account.account_id == account_id)
    ).scalar_one_or_none()
    if account is None:
        raise AuthenticationError("Account not found")

    return AuthenticatedPrincipal(account=account, session=session_record)


def invalidate_session(
    db: OrmSession,
    *,
    session_record: Session,
    auth_clock: AuthClock,
) -> None:
    session_record.invalidated_at = auth_clock.now_iso()
    db.add(session_record)
    db.commit()
