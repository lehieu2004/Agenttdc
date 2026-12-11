import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi import Path as PathParam

from app.core.config import settings
from app.core.security import require_roles
from app.db.models import User, UserRole

router = APIRouter(prefix="/api/content", tags=["content"])


@router.get("/{month}")
def get_month_content(
    month: str = PathParam(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    _: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR)),
) -> dict[str, Any]:
    """Return the month's content plan and scripts, written by the daily content task."""
    path = Path(settings.content_plan_dir) / f"{month}.json"
    if not path.exists():
        return {"month": month, "items": []}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Content plan file is unreadable",
        ) from exc
