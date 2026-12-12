from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
import logging

from app.db.models import ApprovalHistory, ApprovalRequest, ApprovalStatus, Task, User, UserRole
from app.db.session import get_db
from app.schemas.core import (
    ApprovalHistoryOut,
    ApprovalRequestOut,
    DecideApprovalIn,
    ReleaseAssetIn,
    SubmitReviewIn,
)
from app.services.approval_engine import decide_approval, release_asset, submit_for_review
from app.services.telegram_service import notify_waiting_approval
from app.video.service import deliver_if_approved

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


@router.get("", response_model=list[ApprovalRequestOut])
def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApprovalRequest]:
    stmt = select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc())
    if status_filter:
        stmt = stmt.where(ApprovalRequest.approval_status == status_filter)
    return list(db.scalars(stmt).all())


@router.post("/{request_id}/submit", response_model=ApprovalRequestOut)
def submit_approval_request(
    request_id: str,
    payload: SubmitReviewIn,
    background: BackgroundTasks,
    actor: User = Depends(require_roles(UserRole.AGENT_SERVICE, UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> ApprovalRequest:
    req = submit_for_review(db, request_id=request_id, actor=actor, note=payload.note)
    background.add_task(notify_waiting_approval, db.get(Task, req.task_id).title, req.version_id)
    return req


@router.post("/{request_id}/decide", response_model=ApprovalRequestOut)
def decide_approval_request(
    request_id: str,
    payload: DecideApprovalIn,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalRequest:
    req = decide_approval(
        db,
        request_id=request_id,
        decision=payload.decision,
        actor=actor,
        note=payload.note,
    )
    if req.approval_status == ApprovalStatus.APPROVED.value:
        # Agent C videos go to VIDEO/Hoàn thành/<số>/ only now (ADR-0004, ADR-0012).
        try:
            deliver_if_approved(db, req.id, actor)
        except OSError:
            logger.exception("Could not copy the approved video into VIDEO/Hoàn thành")
    return req


@router.post("/{request_id}/release", response_model=ApprovalRequestOut)
def release_approval_asset(
    request_id: str,
    payload: ReleaseAssetIn,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalRequest:
    return release_asset(
        db,
        request_id=request_id,
        requested_scope=payload.requested_scope,
        actor=actor,
    )


@router.get("/{request_id}/history", response_model=list[ApprovalHistoryOut])
def get_approval_history(
    request_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApprovalHistory]:
    return list(
        db.scalars(
            select(ApprovalHistory)
            .where(ApprovalHistory.approval_request_id == request_id)
            .order_by(ApprovalHistory.created_at.asc())
        ).all()
    )
