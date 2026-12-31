from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.config.v1.settings import Settings
from backend.fastapi_application import create_application
from backend.model.database.v1.models import Notification, Task
from backend.utils.v1.clocks import AuthClock, BusinessClock


class MutableBusinessClock(BusinessClock):
    def __init__(self, initial: datetime) -> None:
        super().__init__(isolated_acceptance=False, clock_file=None)
        self._current = initial

    def now(self) -> datetime:
        return self._current

    def advance(self, seconds: int) -> None:
        self._current = self._current + timedelta(seconds=seconds)


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        jwt_secret="test-secret-key-for-isolated-unit-tests-only",
        session_ttl_seconds=3600,
        deadline_evaluator_interval_seconds=1.0,
        isolated_acceptance=False,
        acceptance_clock_file=None,
        acceptance_session_clock_file=None,
    )


def _signup_and_signin(client: TestClient, email: str, password: str) -> dict[str, str]:
    r_up = client.post("/api/auth/signup", json={"email": email, "password": password})
    assert r_up.status_code == 201
    r_in = client.post("/api/auth/signin", json={"email": email, "password": password})
    assert r_in.status_code == 200
    token = r_in.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_create_edit_and_persist_task_across_restart(tmp_path: Path) -> None:
    clock = MutableBusinessClock(datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC))
    settings = _make_settings(tmp_path)

    app1 = create_application(
        settings=settings,
        auth_clock=AuthClock(),
        business_clock=clock,
    )
    with TestClient(app1) as client:
        headers = _signup_and_signin(client, "alice@example.test", "PilotPass!123")
        created = client.post(
            "/api/tasks",
            headers=headers,
            json={
                "title": "Submit report",
                "description": None,
                "deadline_utc": "2026-12-29T15:00:00Z",
            },
        )
        assert created.status_code == 201
        task_data = created.json()
        task_id = task_data["task_id"]
        assert task_id
        assert task_data["description"] is None
        assert task_data["deadline_utc"] == "2026-12-29T15:00:00Z"
        assert task_data["status"] == "Open"

        updated = client.put(
            f"/api/tasks/{task_id}",
            headers=headers,
            json={
                "title": "Submit final report",
                "description": "Include Q4 metrics",
                "deadline_utc": "2026-12-29T15:00:00Z",
            },
        )
        assert updated.status_code == 200
        assert updated.json()["title"] == "Submit final report"
        assert updated.json()["description"] == "Include Q4 metrics"

    app2 = create_application(
        settings=settings,
        auth_clock=AuthClock(),
        business_clock=clock,
    )
    with TestClient(app2) as client:
        r_in = client.post(
            "/api/auth/signin",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        assert r_in.status_code == 200
        headers = {"Authorization": f"Bearer {r_in.json()['access_token']}"}
        listed = client.get("/api/tasks", headers=headers)
        assert listed.status_code == 200
        tasks = listed.json()["tasks"]
        assert len(tasks) == 1
        assert tasks[0]["title"] == "Submit final report"
        assert tasks[0]["description"] == "Include Q4 metrics"
        assert tasks[0]["deadline_utc"] == "2026-12-29T15:00:00Z"


def test_distinct_task_ids_and_owner_isolation(tmp_path: Path) -> None:
    clock = MutableBusinessClock(datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC))
    app = create_application(settings=_make_settings(tmp_path), business_clock=clock)
    with TestClient(app) as client:
        headers_a = _signup_and_signin(client, "alice@example.test", "PilotPass!123")
        headers_b = _signup_and_signin(client, "bob@example.test", "PilotPass!456")

        t1 = client.post(
            "/api/tasks",
            headers=headers_a,
            json={"title": "First", "deadline_utc": "2026-12-29T10:00:00Z"},
        )
        t2 = client.post(
            "/api/tasks",
            headers=headers_a,
            json={"title": "Second", "deadline_utc": "2026-12-29T11:00:00Z"},
        )
        assert t1.status_code == 201
        assert t2.status_code == 201
        assert t1.json()["task_id"] != t2.json()["task_id"]

        task_id = t1.json()["task_id"]
        assert client.get("/api/tasks", headers=headers_b).json()["tasks"] == []
        assert client.get(f"/api/tasks/{task_id}", headers=headers_b).status_code == 403
        assert (
            client.put(
                f"/api/tasks/{task_id}",
                headers=headers_b,
                json={"title": "Tampered", "deadline_utc": "2026-12-29T12:00:00Z"},
            ).status_code
            == 403
        )

        fetched_a = client.get(f"/api/tasks/{task_id}", headers=headers_a)
        assert fetched_a.status_code == 200
        assert fetched_a.json()["title"] == "First"


def test_deadline_boundaries_and_field_validation(tmp_path: Path) -> None:
    clock = MutableBusinessClock(datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC))
    app = create_application(settings=_make_settings(tmp_path), business_clock=clock)
    with TestClient(app) as client:
        headers = _signup_and_signin(client, "alice@example.test", "PilotPass!123")

        # Blank title
        r_blank = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "   ", "deadline_utc": "2026-12-29T10:00:00Z"},
        )
        assert r_blank.status_code == 422
        assert r_blank.json()["field"] == "title"

        # Missing deadline
        r_missing = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Valid title", "deadline_utc": None},
        )
        assert r_missing.status_code == 422
        assert r_missing.json()["field"] == "deadline"

        # now - 1s
        r_past = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Boundary", "deadline_utc": "2026-12-28T09:59:59Z"},
        )
        assert r_past.status_code == 422
        assert r_past.json()["field"] == "deadline"

        # exact now
        r_eq = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Boundary", "deadline_utc": "2026-12-28T10:00:00Z"},
        )
        assert r_eq.status_code == 422
        assert r_eq.json()["field"] == "deadline"

        # now + 1s succeeds
        r_future = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Boundary", "deadline_utc": "2026-12-28T10:00:01Z"},
        )
        assert r_future.status_code == 201
        task_id = r_future.json()["task_id"]

        # Invalid edit preserves original task
        r_bad_edit = client.put(
            f"/api/tasks/{task_id}",
            headers=headers,
            json={"title": "  ", "deadline_utc": "2026-12-29T10:00:00Z"},
        )
        assert r_bad_edit.status_code == 422
        assert r_bad_edit.json()["field"] == "title"

        current = client.get(f"/api/tasks/{task_id}", headers=headers).json()
        assert current["title"] == "Boundary"
        assert current["deadline_utc"] == "2026-12-28T10:00:01Z"


def test_completed_task_cannot_be_edited_and_unauthenticated_denied(
    tmp_path: Path,
) -> None:
    clock = MutableBusinessClock(datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC))
    app = create_application(settings=_make_settings(tmp_path), business_clock=clock)
    with TestClient(app) as client:
        headers = _signup_and_signin(client, "alice@example.test", "PilotPass!123")
        created = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Existing task", "deadline_utc": "2026-12-29T10:00:00Z"},
        )
        assert created.status_code == 201
        task_id = created.json()["task_id"]

        # Unauthenticated create and edit denied
        with TestClient(app) as anon_client:
            assert (
                anon_client.post(
                    "/api/tasks",
                    json={
                        "title": "Unauthorized task",
                        "deadline_utc": "2026-12-29T12:00:00Z",
                    },
                ).status_code
                == 401
            )
            assert (
                anon_client.put(
                    f"/api/tasks/{task_id}",
                    json={
                        "title": "Tampered task",
                        "deadline_utc": "2026-12-29T12:00:00Z",
                    },
                ).status_code
                == 401
            )

        # Mark completed in DB to verify 409 on edit
        with app.state.session_factory() as db:
            task = db.execute(select(Task).where(Task.task_id == task_id)).scalar_one()
            task.completed_at = "2026-12-28T10:05:00Z"
            db.commit()

        r_edit_completed = client.put(
            f"/api/tasks/{task_id}",
            headers=headers,
            json={"title": "Changed", "deadline_utc": "2026-12-29T12:00:00Z"},
        )
        assert r_edit_completed.status_code == 409


def test_status_filtering_and_exact_overdue_boundary(tmp_path: Path) -> None:
    clock = MutableBusinessClock(datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC))
    app = create_application(settings=_make_settings(tmp_path), business_clock=clock)
    with TestClient(app) as client:
        headers = _signup_and_signin(client, "alice@example.test", "PilotPass!123")

        r_open = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Submit tax form", "deadline_utc": "2026-12-28T10:00:05Z"},
        )
        r_later = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Prepare slides", "deadline_utc": "2026-12-28T11:00:00Z"},
        )
        r_done = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Book flight", "deadline_utc": "2026-12-28T12:00:00Z"},
        )
        assert r_open.status_code == 201
        assert r_later.status_code == 201
        assert r_done.status_code == 201

        done_id = r_done.json()["task_id"]
        assert (
            client.post((f"/api/tasks/{done_id}/complete"), headers=headers).status_code
            == 200
        )

        # deadline_utc - 1s: still Open
        clock.advance(4)
        open_tasks = client.get("/api/tasks?status=Open", headers=headers).json()[
            "tasks"
        ]
        assert [t["title"] for t in open_tasks] == ["Submit tax form", "Prepare slides"]
        assert (
            client.get("/api/tasks?status=Overdue", headers=headers).json()["tasks"]
            == []
        )

        # exact deadline_utc: transitions to Overdue
        clock.advance(1)
        open_at = client.get("/api/tasks?status=Open", headers=headers).json()["tasks"]
        overdue_at = client.get("/api/tasks?status=Overdue", headers=headers).json()[
            "tasks"
        ]
        completed_at = client.get(
            "/api/tasks?status=Completed", headers=headers
        ).json()["tasks"]
        assert [t["title"] for t in open_at] == ["Prepare slides"]
        assert [t["title"] for t in overdue_at] == ["Submit tax form"]
        assert [t["title"] for t in completed_at] == ["Book flight"]

        # deadline_utc + 1s: remains Overdue
        clock.advance(1)
        overdue_after = client.get("/api/tasks?status=Overdue", headers=headers).json()[
            "tasks"
        ]
        assert [t["title"] for t in overdue_after] == ["Submit tax form"]


def test_complete_and_delete_clear_alerts_and_persist_across_restart(
    tmp_path: Path,
) -> None:
    clock = MutableBusinessClock(datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC))
    settings = _make_settings(tmp_path)

    app1 = create_application(settings=settings, business_clock=clock)
    with TestClient(app1) as client:
        headers = _signup_and_signin(client, "alice@example.test", "PilotPass!123")
        t_comp = client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Pay utility bill", "deadline_utc": "2026-12-28T10:01:00Z"},
        ).json()
        t_del = client.post(
            "/api/tasks",
            headers=headers,
            json={
                "title": "Cancel subscription",
                "deadline_utc": "2026-12-28T10:01:00Z",
            },
        ).json()

        with app1.state.session_factory() as db:
            db.add(
                Notification(
                    notification_id="ntf-1",
                    task_id=t_comp["task_id"],
                    deadline_utc="2026-12-28T10:01:00Z",
                    read_at=None,
                )
            )
            db.add(
                Notification(
                    notification_id="ntf-2",
                    task_id=t_del["task_id"],
                    deadline_utc="2026-12-28T10:01:00Z",
                    read_at=None,
                )
            )
            db.commit()

        r_comp = client.post(
            (f"/api/tasks/{t_comp['task_id']}/complete"), headers=headers
        )
        assert r_comp.status_code == 200
        assert r_comp.json()["status"] == "Completed"
        assert r_comp.json()["completed_at"] is not None

        r_del = client.delete(f"/api/tasks/{t_del['task_id']}", headers=headers)
        assert r_del.status_code == 200
        assert r_del.json() == {"deleted": True, "task_id": t_del["task_id"]}

        with app1.state.session_factory() as db:
            assert db.execute(select(Notification)).scalars().all() == []

    app2 = create_application(settings=settings, business_clock=clock)
    with TestClient(app2) as client:
        r_in = client.post(
            "/api/auth/signin",
            json={"email": "alice@example.test", "password": "PilotPass!123"},
        )
        headers = {"Authorization": f"Bearer {r_in.json()['access_token']}"}
        all_tasks = client.get("/api/tasks?status=All", headers=headers).json()["tasks"]
        assert len(all_tasks) == 1
        assert all_tasks[0]["task_id"] == t_comp["task_id"]
        assert all_tasks[0]["status"] == "Completed"
        assert (
            client.get((f"/api/tasks/{t_del['task_id']}"), headers=headers).status_code
            == 404
        )


def test_complete_and_delete_enforce_owner_and_auth(tmp_path: Path) -> None:
    clock = MutableBusinessClock(datetime(2026, 12, 28, 10, 0, 0, tzinfo=UTC))
    app = create_application(settings=_make_settings(tmp_path), business_clock=clock)
    with TestClient(app) as client:
        headers_a = _signup_and_signin(client, "alice@example.test", "PilotPass!123")
        headers_b = _signup_and_signin(client, "bob@example.test", "PilotPass!456")

        created = client.post(
            "/api/tasks",
            headers=headers_a,
            json={"title": "Private review", "deadline_utc": "2026-12-29T10:00:00Z"},
        )
        task_id = created.json()["task_id"]

        assert (
            client.post(f"/api/tasks/{task_id}/complete", headers=headers_b).status_code
            == 403
        )
        assert (
            client.delete((f"/api/tasks/{task_id}"), headers=headers_b).status_code
            == 403
        )
        with TestClient(app) as anon_client:
            assert anon_client.post(f"/api/tasks/{task_id}/complete").status_code == 401
            assert anon_client.delete(f"/api/tasks/{task_id}").status_code == 401
        assert (
            client.post(
                "/api/tasks/nonexistent/complete", headers=headers_a
            ).status_code
            == 404
        )
        assert (
            client.delete("/api/tasks/nonexistent", headers=headers_a).status_code
            == 404
        )

        current = client.get(f"/api/tasks/{task_id}", headers=headers_a).json()
        assert current["status"] == "Open"
        assert current["completed_at"] is None
