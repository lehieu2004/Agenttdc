from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.models import Department, Task, User, UserRole
from app.db.session import get_db
from app.schemas.core import AssetVersionCreate, TaskCreate, TaskOut, VersionWithApprovalOut
from app.services.approval_engine import create_asset_version_draft
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskOut])
def list_tasks(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Task]:
    return list(db.scalars(select(Task).order_by(Task.created_at.desc())).all())


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    actor: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR, UserRole.AGENT_SERVICE)),
    db: Session = Depends(get_db),
) -> Task:
    if db.get(Department, payload.department_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    task = Task(
        title=payload.title,
        description=payload.description,
        department_id=payload.department_id,
        target_scope=payload.target_scope,
        created_by_id=actor.id,
        assigned_agent_code=payload.assigned_agent_code,
    )
    db.add(task)
    db.flush()
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="TASK_CREATED",
        resource_type="task",
        resource_id=task.id,
        detail=f"scope={task.target_scope}",
    )
    db.commit()
    db.refresh(task)
    return task


@router.post(
    "/{task_id}/versions",
    response_model=VersionWithApprovalOut,
    status_code=status.HTTP_201_CREATED,
)
def create_task_version(
    task_id: str,
    payload: AssetVersionCreate,
    actor: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR, UserRole.AGENT_SERVICE)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    asset, req = create_asset_version_draft(
        db,
        task=task,
        approval_scope=payload.approval_scope,
        artifact_uri=payload.artifact_uri,
        summary=payload.summary,
        actor=actor,
    )
    return {"asset_version": asset, "approval_request": req}
