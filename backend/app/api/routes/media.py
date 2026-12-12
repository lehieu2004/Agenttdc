import logging
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.models import AgentRun, ApprovalRequest, ApprovalStatus, AssetVersion, Task, User, UserRole, VideoEditRun
from app.db.session import get_db
from app.schemas.core import VersionWithApprovalOut
from app.services.approval_engine import create_asset_version_draft, submit_for_review
from app.services.artifact_integrity import read_sealed_artifact
from app.services.audit_service import record_audit_log
from app.services.media_pipeline import produce_media_asset
from app.services.storage_service import upload_media_artifact
from app.services.telegram_service import notify_waiting_approval

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/media", tags=["media"])


def _guess_media_type(uri: str) -> tuple[str, str]:
    if uri.endswith(".png"):
        return "image/png", "png"
    return "video/mp4", "mp4"


@router.post(
    "/tasks/{task_id}/produce",
    response_model=VersionWithApprovalOut,
    status_code=status.HTTP_201_CREATED,
)
def produce_media_for_task(
    task_id: str,
    background: BackgroundTasks,
    actor: User = Depends(require_roles(UserRole.AGENT_SERVICE, UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Run Media Production Pipeline (render + FFprobe QC + upload) and submit IN_REVIEW."""
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    run = AgentRun(
        agent_code="media_producer",
        task_id=task.id,
        status="RUNNING",
        model_used="pending",
    )
    db.add(run)
    db.flush()

    try:
        produced = produce_media_asset(
            task_id=task.id,
            title=task.title,
            description=task.description,
            target_scope=task.target_scope,
        )
    except ValueError as exc:
        run.status = "FAILED"
        run.output_summary = str(exc)
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    run.status = "SUCCEEDED"
    run.model_used = produced.model_used
    run.output_summary = produced.object_key
    run.finished_at = datetime.now(timezone.utc)

    artifact_uri = upload_media_artifact(
        produced.local_path,
        produced.object_key,
        produced.content_type,
    )
    asset, req = create_asset_version_draft(
        db,
        task=task,
        approval_scope=task.target_scope,
        artifact_uri=artifact_uri,
        summary=produced.summary,
        actor=actor,
    )
    req = submit_for_review(
        db,
        request_id=req.id,
        actor=actor,
        note="AI Controller QC passed via ffprobe",
    )
    background.add_task(notify_waiting_approval, task.title, req.version_id)
    return {"asset_version": asset, "approval_request": req}


@router.get("/assets/{asset_version_id}/preview")
def preview_media_asset(
    asset_version_id: str,
    actor: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR, UserRole.AGENT_SERVICE)),
    db: Session = Depends(get_db),
) -> Response:
    """Stream media asset for Director preview on Dashboard."""
    asset = db.get(AssetVersion, asset_version_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset version not found")

    data = read_sealed_artifact(db, asset, actor)
    media_type, _ = _guess_media_type(asset.artifact_uri)
    return Response(content=data, media_type=media_type)


@router.get("/assets/{asset_version_id}/download")
def download_approved_media_asset(
    asset_version_id: str,
    actor: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Download official media asset ONLY when Human Director has approved it."""
    if actor.role != UserRole.HUMAN_DIRECTOR.value:
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="UNAUTHORIZED_DOWNLOAD_BLOCKED",
            resource_type="asset_version",
            resource_id=asset_version_id,
            detail="Non-director attempted official download",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HUMAN_DIRECTOR can download official approved assets",
        )

    asset = db.get(AssetVersion, asset_version_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset version not found")

    req = db.scalar(select(ApprovalRequest).where(ApprovalRequest.asset_version_id == asset.id))
    allowed_statuses = {ApprovalStatus.APPROVED.value, ApprovalStatus.RELEASED.value}
    if req is None or req.approval_status not in allowed_statuses:
        current_status = req.approval_status if req else "UNKNOWN"
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="UNAPPROVED_DOWNLOAD_BLOCKED",
            resource_type="asset_version",
            resource_id=asset.version_id,
            detail=f"Blocked download while status={current_status}",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Asset must be APPROVED before download; current status is {current_status}",
        )

    data = read_sealed_artifact(db, asset, actor)
    media_type, ext = _guess_media_type(asset.artifact_uri)
    filename = f"{asset.version_id}_{asset.approval_scope}.{ext}"
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------- Agent C: video editor (ADR-0012) ----------

class VideoEditIn(BaseModel):
    folder_no: str
    script_date: str
    overrides: dict | None = None
    revision_note: str = ""


def _run_video_edit(payload: dict, actor_id: str) -> None:
    from app.db.session import SessionLocal
    from app.video.service import VideoEditError, edit_video

    with SessionLocal() as db:
        actor = db.get(User, actor_id)
        try:
            edit_video(db, actor=actor, **payload)
        except VideoEditError as exc:
            logger.warning("Video edit failed: %s", exc)


@router.post("/video-edit", status_code=status.HTTP_202_ACCEPTED)
def start_video_edit(
    payload: VideoEditIn,
    background: BackgroundTasks,
    actor: User = Depends(require_roles(UserRole.AGENT_SERVICE, UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Check the inputs now, then edit in the background (a few minutes); result appears for approval."""
    from app.video import standard
    from app.video.service import VideoEditError, approved_script, source_folder

    try:
        standard.Overrides.from_dict(payload.overrides)
        folder = source_folder(payload.folder_no)
        if not folder.is_dir():
            raise VideoEditError(f"Không có thư mục VIDEO/Video gốc/{payload.folder_no}.")
        approved_script(db, payload.script_date)
    except (VideoEditError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    background.add_task(_run_video_edit, payload.model_dump(), actor.id)
    return {"status": "Đang dựng", "folder_no": payload.folder_no}


@router.get("/video-edit/runs")
def list_video_edit_runs(
    folder_no: str | None = None,
    actor: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR, UserRole.AGENT_SERVICE)),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    """Every edit with its measurements and warnings (read only; Agent E reads this too)."""
    import json

    query = select(VideoEditRun).order_by(VideoEditRun.created_at.desc()).limit(100)
    if folder_no:
        query = query.where(VideoEditRun.folder_no == folder_no)
    return [
        {
            "id": r.id,
            "folder_no": r.folder_no,
            "script_date": r.script_date,
            "status": r.status,
            "asset_version_id": r.asset_version_id,
            "standard_version": r.standard_version,
            "metrics": json.loads(r.metrics),
            "warnings": json.loads(r.warnings),
            "overrides": json.loads(r.overrides),
            "revision_note": r.revision_note,
            "created_at": r.created_at.isoformat(),
        }
        for r in db.scalars(query)
    ]
