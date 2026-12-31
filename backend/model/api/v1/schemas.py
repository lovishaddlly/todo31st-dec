from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    server_time_utc: str


class AuthCredentialsRequest(BaseModel):
    email: str
    password: str


class SignUpResponse(BaseModel):
    account_id: str
    email: str


class SignInResponse(BaseModel):
    account_id: str
    email: str
    session_id: str
    expires_at: str
    access_token: str


class SignOutResponse(BaseModel):
    signed_out: bool


class SessionResponse(BaseModel):
    account_id: str
    email: str
    session_id: str
    expires_at: str


class TaskItem(BaseModel):
    task_id: str
    owner_account_id: str
    title: str
    description: str | None
    deadline_utc: str
    completed_at: str | None
    status: Literal["Open", "Overdue", "Completed"]


class TaskListResponse(BaseModel):
    tasks: list[TaskItem]
    server_time_utc: str


class NotificationItem(BaseModel):
    notification_id: str
    task_id: str
    task_title: str
    deadline_utc: str
    read_at: str | None
    message: str


class NotificationListResponse(BaseModel):
    notifications: list[NotificationItem]
    unread_count: int


class UnreadCountResponse(BaseModel):
    unread_count: int


class TaskCreateRequest(BaseModel):
    title: str = ""
    description: str | None = None
    deadline_utc: str | None = None


class TaskUpdateRequest(BaseModel):
    title: str = ""
    description: str | None = None
    deadline_utc: str | None = None


class TaskDeleteResponse(BaseModel):
    deleted: bool
    task_id: str
