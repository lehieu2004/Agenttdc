from collections.abc import Callable

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.db.models import User, UserRole
from app.db.session import get_db
from app.services.audit_service import record_audit_log


def get_current_user(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and validate the active caller from X-User-Id header (fail-closed)."""
    if not x_user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-User-Id authentication header",
        )
    user = db.get(User, x_user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive user",
        )
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User, Session], User]:
    """Build a FastAPI dependency that enforces RBAC and audits denied attempts."""
    allowed = {role.value for role in allowed_roles}

    def _dependency(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if current_user.role not in allowed:
            record_audit_log(
                db,
                actor_id=current_user.id,
                actor_role=current_user.role,
                action="RBAC_DENIED",
                resource_type="endpoint",
                resource_id=",".join(sorted(allowed)),
                detail=f"Role {current_user.role} is not permitted; required {sorted(allowed)}",
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return current_user

    return _dependency
