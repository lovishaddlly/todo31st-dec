from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.config.v1.settings import ConfigurationError, Settings, load_settings
from backend.fastapi_application import create_application
from backend.model.database.v1.models import Account, Session
from backend.utils.v1.clocks import AuthClock, BusinessClock


class MutableAuthClock(AuthClock):
    def __init__(self, initial: datetime) -> None:
        super().__init__(isolated_acceptance=False, session_clock_file=None)
        self._current = initial

    def now(self) -> datetime:
        return self._current

    def advance(self, seconds: int) -> None:
        self._current = self._current + timedelta(seconds=seconds)


def _make_settings(tmp_path: Path, session_ttl: int = 60) -> Settings:
    return Settings(
        data_dir=tmp_path,
        jwt_secret="test-secret-key-for-isolated-unit-tests-only",
        session_ttl_seconds=session_ttl,
        deadline_evaluator_interval_seconds=1.0,
        isolated_acceptance=False,
        acceptance_clock_file=None,
        acceptance_session_clock_file=None,
    )


def test_missing_required_configuration_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("AIAE_DATA_DIR", raising=False)
    monkeypatch.setenv("JWT_SECRET", "abc")
    with pytest.raises(ConfigurationError):
        load_settings()

    monkeypatch.setenv("AIAE_DATA_DIR", "/tmp/aiae-test")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ConfigurationError):
        load_settings()


def test_signup_hashes_password_and_signin_creates_session(tmp_path: Path) -> None:
    clock = MutableAuthClock(datetime(2026, 12, 28, 9, 0, 0, tzinfo=UTC))
    app = create_application(
        settings=_make_settings(tmp_path),
        auth_clock=clock,
        business_clock=BusinessClock(),
    )
    with TestClient(app) as client:
        res_a = client.post(
            "/api/auth/signup",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        assert res_a.status_code == 201
        res_b = client.post(
            "/api/auth/signup",
            json={"email": "bob@example.test", "password": "PilotPass!456"},
        )
        assert res_b.status_code == 201

        signin_a = client.post(
            "/api/auth/signin",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        assert signin_a.status_code == 200
        data_a = signin_a.json()
        assert data_a["email"] == "alice@example.test"
        assert data_a["session_id"]

        with app.state.session_factory() as db:
            accounts = db.execute(select(Account)).scalars().all()
            assert len(accounts) == 2
            for acc in accounts:
                assert acc.account_id
                assert "PilotPass" not in acc.password_hash
                assert acc.password_hash.startswith("$argon2")

            sessions = db.execute(select(Session)).scalars().all()
            assert len(sessions) == 1
            assert sessions[0].session_id == data_a["session_id"]
            assert sessions[0].invalidated_at is None


def test_duplicate_email_signup_rejected_and_existing_preserved(
    tmp_path: Path,
) -> None:
    app = create_application(settings=_make_settings(tmp_path))
    with TestClient(app) as client:
        r1 = client.post(
            "/api/auth/signup",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        assert r1.status_code == 201

        r2 = client.post(
            "/api/auth/signup",
            json={"email": "alice@example.test", "password": "OtherPass!999"},
        )
        assert r2.status_code == 409
        assert r2.json()["field"] == "email"

        signin = client.post(
            "/api/auth/signin",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        assert signin.status_code == 200


def test_invalid_credentials_denied(tmp_path: Path) -> None:
    app = create_application(settings=_make_settings(tmp_path))
    with TestClient(app) as client:
        client.post(
            "/api/auth/signup",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        bad_pw = client.post(
            "/api/auth/signin",
            json={"email": "alice@example.test", "password": "WrongPass"},
        )
        assert bad_pw.status_code == 401

        unknown = client.post(
            "/api/auth/signin",
            json={"email": "unknown@example.test", "password": "PilotPass!123"},
        )
        assert unknown.status_code == 401


def test_signout_invalidates_session_and_blocks_replay(tmp_path: Path) -> None:
    app = create_application(settings=_make_settings(tmp_path))
    with TestClient(app) as client:
        client.post(
            "/api/auth/signup",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        signin = client.post(
            "/api/auth/signin",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        token = signin.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        assert client.get("/api/tasks", headers=headers).status_code == 200
        assert client.get("/api/notifications", headers=headers).status_code == 200

        signout = client.post("/api/auth/signout", headers=headers)
        assert signout.status_code == 200
        assert signout.json() == {"signed_out": True}

        assert client.get("/api/auth/session", headers=headers).status_code == 401
        assert client.get("/api/tasks", headers=headers).status_code == 401
        assert client.get("/api/notifications", headers=headers).status_code == 401
        assert (
            client.get("/api/notifications/unread-count", headers=headers).status_code
            == 401
        )


def test_session_expiration_boundaries(tmp_path: Path) -> None:
    clock = MutableAuthClock(datetime(2026, 12, 28, 9, 0, 0, tzinfo=UTC))
    app = create_application(
        settings=_make_settings(tmp_path, session_ttl=60),
        auth_clock=clock,
    )
    with TestClient(app) as client:
        client.post(
            "/api/auth/signup",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        signin = client.post(
            "/api/auth/signin",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        token = signin.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # expires_at - 1s: still valid
        clock.advance(59)
        assert client.get("/api/auth/session", headers=headers).status_code == 200

        # exact expires_at: expired
        clock.advance(1)
        assert client.get("/api/auth/session", headers=headers).status_code == 401

        # expires_at + 1s: expired
        clock.advance(1)
        assert client.get("/api/tasks", headers=headers).status_code == 401


def test_unauthenticated_requests_denied(tmp_path: Path) -> None:
    app = create_application(settings=_make_settings(tmp_path))
    with TestClient(app) as client:
        assert client.get("/api/auth/session").status_code == 401
        assert client.get("/api/tasks").status_code == 401
        assert client.get("/api/notifications").status_code == 401
        assert client.get("/api/notifications/unread-count").status_code == 401
        assert client.get("/api/nonexistent").status_code == 404
