from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.models import Department, User, UserRole
from app.db.session import get_db
from app.schemas.core import DepartmentCreate, DepartmentOut, UserCreate, UserOut
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/api/org", tags=["organization"])


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Department]:
    return list(db.scalars(select(Department).order_by(Department.code)).all())


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    actor: User = Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> Department:
    if db.scalar(select(Department).where(Department.code == payload.code)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Department code already exists")
    dept = Department(code=payload.code, name=payload.name)
    db.add(dept)
    db.flush()
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="DEPARTMENT_CREATED",
        resource_type="department",
        resource_id=dept.id,
        detail=dept.code,
    )
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/users", response_model=list[UserOut])
def list_users(
    _: User = Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> list[User]:
    return list(db.scalars(select(User).order_by(User.username)).all())


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    actor: User = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
) -> User:
    if payload.role not in {r.value for r in UserRole}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")
    if payload.role == UserRole.HUMAN_DIRECTOR.value:
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="DIRECTOR_CREATION_BLOCKED",
            resource_type="user",
            resource_id=payload.username,
            detail="System Admin may not grant content approval rights",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Human Director accounts cannot be created through the API",
        )
    if db.scalar(select(User).where(User.username == payload.username)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists")
    user = User(
        username=payload.username,
        display_name=payload.display_name,
        role=payload.role,
        department_id=payload.department_id,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="USER_CREATED",
        resource_type="user",
        resource_id=user.id,
        detail=f"{user.username} ({user.role})",
    )
    db.commit()
    db.refresh(user)
    return user
