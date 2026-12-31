from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session as OrmSession

from backend.model.api.v1.schemas import TaskItem
from backend.model.database.v1.models import Notification, Task
from backend.utils.v1.clocks import format_utc_iso, parse_utc_iso

TaskStatus = Literal["Open", "Overdue", "Completed"]


class TaskValidationError(Exception):
    def __init__(self, detail: str, field: Literal["title", "deadline"]) -> None:
        super().__init__(detail)
        self.detail = detail
        self.field = field


class TaskNotFoundError(Exception):
    def __init__(self, detail: str = "Task not found") -> None:
        super().__init__(detail)
        self.detail = detail


class TaskForbiddenError(Exception):
    def __init__(self, detail: str = "Access denied") -> None:
        super().__init__(detail)
        self.detail = detail


class TaskConflictError(Exception):
    def __init__(self, detail: str = "Completed tasks cannot be edited") -> None:
        super().__init__(detail)
        self.detail = detail


def derive_task_status(task: Task, now_utc: datetime) -> TaskStatus:
    if task.completed_at is not None:
        return "Completed"
    deadline_dt = parse_utc_iso(task.deadline_utc)
    if deadline_dt <= now_utc:
        return "Overdue"
    return "Open"


def to_task_item(task: Task, now_utc: datetime) -> TaskItem:
    return TaskItem(
        task_id=task.task_id,
        owner_account_id=task.owner_account_id,
        title=task.title,
        description=task.description,
        deadline_utc=task.deadline_utc,
        completed_at=task.completed_at,
        status=derive_task_status(task, now_utc),
    )


def _normalize_title(raw_title: str | None) -> str:
    if raw_title is None:
        raise TaskValidationError("Title is required.", "title")
    stripped = raw_title.strip()
    if not stripped:
        raise TaskValidationError("Title is required.", "title")
    return stripped


def _normalize_description(raw_description: str | None) -> str | None:
    if raw_description is None:
        return None
    stripped = raw_description.strip()
    return stripped if stripped else None


def _parse_future_deadline(raw_deadline: str | None, now_utc: datetime) -> str:
    if raw_deadline is None or not raw_deadline.strip():
        raise TaskValidationError("Deadline is required.", "deadline")
    candidate = raw_deadline.strip()
    if "T" not in candidate and " " not in candidate:
        raise TaskValidationError(
            "Deadline must include both date and time.",
            "deadline",
        )
    try:
        parsed = parse_utc_iso(candidate)
    except ValueError as exc:
        raise TaskValidationError(
            "Deadline must be a valid ISO-8601 date and time.",
            "deadline",
        ) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    else:
        parsed = parsed.astimezone(UTC)
    if parsed <= now_utc:
        raise TaskValidationError(
            "Deadline must be strictly in the future.",
            "deadline",
        )
    return format_utc_iso(parsed)


def list_tasks_for_owner(
    db: OrmSession,
    *,
    owner_account_id: str,
    status_filter: Literal["All", "Open", "Overdue", "Completed"],
    now_utc: datetime,
) -> list[TaskItem]:
    stmt = (
        select(Task)
        .where(Task.owner_account_id == owner_account_id)
        .order_by(Task.deadline_utc.asc(), Task.task_id.asc())
    )
    tasks = db.scalars(stmt).all()
    items = [to_task_item(task, now_utc) for task in tasks]
    if status_filter == "All":
        return items
    return [item for item in items if item.status == status_filter]


def create_task_for_owner(
    db: OrmSession,
    *,
    owner_account_id: str,
    title: str | None,
    description: str | None,
    deadline_utc: str | None,
    now_utc: datetime,
) -> TaskItem:
    clean_title = _normalize_title(title)
    clean_description = _normalize_description(description)
    clean_deadline_utc = _parse_future_deadline(deadline_utc, now_utc)
    task = Task(
        task_id=f"tsk_{uuid4().hex}",
        owner_account_id=owner_account_id,
        title=clean_title,
        description=clean_description,
        deadline_utc=clean_deadline_utc,
        completed_at=None,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return to_task_item(task, now_utc)


def _get_owned_task(
    db: OrmSession,
    *,
    task_id: str,
    owner_account_id: str,
) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise TaskNotFoundError()
    if task.owner_account_id != owner_account_id:
        raise TaskForbiddenError()
    return task


def get_task_for_owner(
    db: OrmSession,
    *,
    task_id: str,
    owner_account_id: str,
    now_utc: datetime,
) -> TaskItem:
    task = _get_owned_task(db, task_id=task_id, owner_account_id=owner_account_id)
    return to_task_item(task, now_utc)


def update_task_for_owner(
    db: OrmSession,
    *,
    task_id: str,
    owner_account_id: str,
    title: str | None,
    description: str | None,
    deadline_utc: str | None,
    now_utc: datetime,
) -> TaskItem:
    task = _get_owned_task(db, task_id=task_id, owner_account_id=owner_account_id)
    if task.completed_at is not None:
        raise TaskConflictError()
    clean_title = _normalize_title(title)
    clean_description = _normalize_description(description)
    clean_deadline_utc = _parse_future_deadline(deadline_utc, now_utc)

    task.title = clean_title
    task.description = clean_description
    task.deadline_utc = clean_deadline_utc
    db.execute(delete(Notification).where(Notification.task_id == task.task_id))
    db.commit()
    db.refresh(task)
    return to_task_item(task, now_utc)


def complete_task_for_owner(
    db: OrmSession,
    *,
    task_id: str,
    owner_account_id: str,
    now_utc: datetime,
) -> TaskItem:
    task = _get_owned_task(db, task_id=task_id, owner_account_id=owner_account_id)
    if task.completed_at is None:
        task.completed_at = format_utc_iso(now_utc)
    db.execute(delete(Notification).where(Notification.task_id == task.task_id))
    db.commit()
    db.refresh(task)
    return to_task_item(task, now_utc)


def delete_task_for_owner(
    db: OrmSession,
    *,
    task_id: str,
    owner_account_id: str,
) -> str:
    task = _get_owned_task(db, task_id=task_id, owner_account_id=owner_account_id)
    db.execute(delete(Notification).where(Notification.task_id == task.task_id))
    db.delete(task)
    db.commit()
    return task_id
