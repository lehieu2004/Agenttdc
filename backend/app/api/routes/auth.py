from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Department, User
from app.db.session import get_db
from app.schemas.core import DepartmentOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/dev-personas")
def list_dev_personas(db: Session = Depends(get_db)) -> dict[str, object]:
    """Return seeded dev personas and departments when APP_ENV=development."""
    if settings.app_env != "development":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Dev personas endpoint is disabled outside development",
        )
    users = list(db.scalars(select(User).order_by(User.username)).all())
    departments = list(db.scalars(select(Department).order_by(Department.code)).all())
    return {
        "users": [UserOut.model_validate(u) for u in users],
        "departments": [DepartmentOut.model_validate(d) for d in departments],
    }
