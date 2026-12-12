"""Agent D check reports on the Dashboard, next to the approve button (ADR-0013)."""
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.models import ApprovalRequest, ApprovalStatus, AssetVersion, QcReport, User, UserRole
from app.db.session import get_db
from app.qc.service import QcError, check_version, latest_report, override, report_out
from app.services.audit_service import record_audit_log
from app.services.storage_service import read_media_artifact

router = APIRouter(prefix="/api/qc", tags=["qc"])


class OverrideIn(BaseModel):
    reason: str


def _asset(db: Session, asset_version_id: str) -> AssetVersion:
    asset = db.get(AssetVersion, asset_version_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không có phiên bản này")
    return asset


@router.get("/versions/{asset_version_id}")
def version_report(
    asset_version_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Latest report of one version, and how many times it was checked. None when never checked."""
    _asset(db, asset_version_id)
    history = db.scalars(select(QcReport).where(QcReport.asset_version_id == asset_version_id)
                         .order_by(QcReport.created_at.desc())).all()
    return {"report": report_out(latest_report(db, asset_version_id)),
            "history": [{"id": r.id, "verdict": r.verdict, "outcome": r.outcome, "note": r.note,
                         "created_at": r.created_at.isoformat()} for r in history]}


@router.get("/reports")
def recent_reports(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Latest report of each recently checked version, newest first."""
    rows = db.scalars(select(QcReport).order_by(QcReport.created_at.desc()).limit(200)).all()
    seen, out = set(), []
    for r in rows:
        if r.asset_version_id not in seen:
            seen.add(r.asset_version_id)
            out.append(report_out(r))
    return out[:50]


@router.post("/versions/{asset_version_id}/check")
def check_again(
    asset_version_id: str,
    _: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> dict:
    """The Director asks Agent D to check a draft again (after a fix, or after a failed check)."""
    _asset(db, asset_version_id)
    try:
        return report_out(check_version(db, asset_version_id))
    except QcError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/versions/{asset_version_id}/override")
def send_anyway(
    asset_version_id: str,
    payload: OverrideIn,
    director: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> dict:
    """Director only: send a returned video to approval anyway, with a reason (kept in the report)."""
    _asset(db, asset_version_id)
    try:
        return report_out(override(db, asset_version_id, director, payload.reason))
    except QcError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/versions/{asset_version_id}/preview")
def preview_checked_draft(
    asset_version_id: str,
    director: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> Response:
    """Director only: watch a video Agent D returned (still a draft, so not sealed yet).

    Served only if the file is byte for byte the one Agent D checked.
    """
    asset = _asset(db, asset_version_id)
    req = db.scalar(select(ApprovalRequest).where(ApprovalRequest.asset_version_id == asset.id))
    report = latest_report(db, asset.id)
    if req is None or req.approval_status != ApprovalStatus.DRAFT.value or report is None or not report.file_sha256:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Video này không phải bản Agent D đã trả lại")
    data = read_media_artifact(asset.artifact_uri)
    if hashlib.sha256(data).hexdigest() != report.file_sha256:
        record_audit_log(db, actor_id=director.id, actor_role=director.role, action="ARTIFACT_INTEGRITY_FAILED",
                         resource_type="asset_version", resource_id=asset.version_id,
                         detail="draft differs from the file Agent D checked")
        db.commit()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tệp đã khác bản Agent D kiểm")
    return Response(content=data, media_type="video/mp4")
