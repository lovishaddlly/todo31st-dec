from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session as OrmSession

from backend.core.v1.api.dependencies import (
    get_business_clock,
    get_current_principal,
    get_db,
)
from backend.core.v1.services.auth_service import AuthenticatedPrincipal
from backend.core.v1.services.task_service import (
    TaskConflictError,
    TaskForbiddenError,
    TaskNotFoundError,
    TaskValidationError,
    complete_task_for_owner,
    create_task_for_owner,
    delete_task_for_owner,
    get_task_for_owner,
    list_tasks_for_owner,
    update_task_for_owner,
)
from backend.model.api.v1.schemas import (
    TaskCreateRequest,
    TaskDeleteResponse,
    TaskItem,
    TaskListResponse,
    TaskUpdateRequest,
)
from backend.utils.v1.clocks import BusinessClock, format_utc_iso

router = APIRouter(prefix="/api", tags=["tasks"])


@router.get("/tasks", response_model=TaskListResponse)
def list_tasks(
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    db: Annotated[OrmSession, Depends(get_db)],
    business_clock: Annotated[BusinessClock, Depends(get_business_clock)],
    status_filter: Annotated[
        Literal["All", "Open", "Overdue", "Completed"],
        Query(alias="status"),
    ] = "All",
) -> TaskListResponse:
    now_utc = business_clock.now()
    items = list_tasks_for_owner(
        db,
        owner_account_id=principal.account.account_id,
        status_filter=status_filter,
        now_utc=now_utc,
    )
    return TaskListResponse(tasks=items, server_time_utc=format_utc_iso(now_utc))


@router.post(
    "/tasks",
    response_model=TaskItem,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    payload: TaskCreateRequest,
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    db: Annotated[OrmSession, Depends(get_db)],
    business_clock: Annotated[BusinessClock, Depends(get_business_clock)],
) -> TaskItem | JSONResponse:
    try:
        return create_task_for_owner(
            db,
            owner_account_id=principal.account.account_id,
            title=payload.title,
            description=payload.description,
            deadline_utc=payload.deadline_utc,
            now_utc=business_clock.now(),
        )
    except TaskValidationError as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": exc.detail, "field": exc.field},
        )


@router.get("/tasks/{task_id}", response_model=TaskItem)
def get_task(
    task_id: str,
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    db: Annotated[OrmSession, Depends(get_db)],
    business_clock: Annotated[BusinessClock, Depends(get_business_clock)],
) -> TaskItem | JSONResponse:
    try:
        return get_task_for_owner(
            db,
            task_id=task_id,
            owner_account_id=principal.account.account_id,
            now_utc=business_clock.now(),
        )
    except TaskNotFoundError as exc:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.detail},
        )
    except TaskForbiddenError as exc:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.detail},
        )


@router.put("/tasks/{task_id}", response_model=TaskItem)
def update_task(
    task_id: str,
    payload: TaskUpdateRequest,
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    db: Annotated[OrmSession, Depends(get_db)],
    business_clock: Annotated[BusinessClock, Depends(get_business_clock)],
) -> TaskItem | JSONResponse:
    try:
        return update_task_for_owner(
            db,
            task_id=task_id,
            owner_account_id=principal.account.account_id,
            title=payload.title,
            description=payload.description,
            deadline_utc=payload.deadline_utc,
            now_utc=business_clock.now(),
        )
    except TaskNotFoundError as exc:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.detail},
        )
    except TaskForbiddenError as exc:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.detail},
        )
    except TaskConflictError as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": exc.detail},
        )
    except TaskValidationError as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": exc.detail, "field": exc.field},
        )


@router.post("/tasks/{task_id}/complete", response_model=TaskItem)
def complete_task(
    task_id: str,
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    db: Annotated[OrmSession, Depends(get_db)],
    business_clock: Annotated[BusinessClock, Depends(get_business_clock)],
) -> TaskItem | JSONResponse:
    try:
        return complete_task_for_owner(
            db,
            task_id=task_id,
            owner_account_id=principal.account.account_id,
            now_utc=business_clock.now(),
        )
    except TaskNotFoundError as exc:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.detail},
        )
    except TaskForbiddenError as exc:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.detail},
        )


@router.delete("/tasks/{task_id}", response_model=TaskDeleteResponse)
def delete_task(
    task_id: str,
    principal: Annotated[AuthenticatedPrincipal, Depends(get_current_principal)],
    db: Annotated[OrmSession, Depends(get_db)],
) -> TaskDeleteResponse | JSONResponse:
    try:
        deleted_id = delete_task_for_owner(
            db,
            task_id=task_id,
            owner_account_id=principal.account.account_id,
        )
        return TaskDeleteResponse(deleted=True, task_id=deleted_id)
    except TaskNotFoundError as exc:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": exc.detail},
        )
    except TaskForbiddenError as exc:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": exc.detail},
        )
