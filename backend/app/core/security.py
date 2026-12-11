from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db.models import User, UserRole
from app.db.session import get_db
from app.services.audit_service import record_audit_log
from app.services.auth_service import resolve_session


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the caller from a session token (fail-closed)."""
    user = resolve_session(db, credentials.credentials) if credentials else None
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login required or session expired",
            headers={"WWW-Authenticate": "Bearer"},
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
