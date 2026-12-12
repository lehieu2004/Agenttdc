from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi import Path as PathParam
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.db.models import User, UserRole
from app.db.session import get_db
from app.services.script_service import ScriptReviewError, add_reviews, is_day, load_plan, review_script

router = APIRouter(prefix="/api/content", tags=["content"])


class ScriptReviewIn(BaseModel):
    decision: Literal["APPROVED", "REVISION_REQUIRED"]
    script_sha256: str = Field(..., pattern=r"^[0-9a-f]{64}$")
    note: str = Field("", max_length=2000)


@router.get("/{month}")
def get_month_content(
    month: str = PathParam(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    _: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return the month's content plan and scripts, with the decision on each script."""
    try:
        plan = load_plan(month)
    except (OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Content plan file is unreadable",
        ) from exc
    return add_reviews(db, plan) if plan else {"month": month, "items": []}


@router.post("/{day}/review", status_code=status.HTTP_204_NO_CONTENT)
def review_day_script(
    day: str,
    payload: ScriptReviewIn,
    actor: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> None:
    """Approve a script or ask for changes."""
    if not is_day(day):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Script not found")
    try:
        review_script(
            db,
            actor=actor,
            day=day,
            sha256=payload.script_sha256,
            status=payload.decision,
            channel="web",
            note=payload.note,
        )
    except ScriptReviewError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
