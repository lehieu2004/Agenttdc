from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    ApprovalHistory,
    ArtifactChecksum,
    ApprovalRequest,
    ApprovalStatus,
    AssetVersion,
    Task,
    TaskStatus,
    User,
    UserRole,
)
from app.services.artifact_integrity import (
    read_sealed_artifact,
    seal_artifact,
    validate_artifact_uri,
)
from app.services.audit_service import record_audit_log

# A new version replaces every earlier version that is approved or could still become so.
SUPERSEDABLE = {
    ApprovalStatus.DRAFT.value,
    ApprovalStatus.IN_REVIEW.value,
    ApprovalStatus.APPROVED.value,
    ApprovalStatus.RELEASED.value,
}

DIRECTOR_DECISIONS = {
    ApprovalStatus.APPROVED.value,
    ApprovalStatus.REVISION_REQUIRED.value,
    ApprovalStatus.REJECTED.value,
}


def _add_history(
    db: Session,
    *,
    request: ApprovalRequest,
    from_status: str | None,
    to_status: str,
    actor: User,
    note: str = "",
) -> None:
    db.add(
        ApprovalHistory(
            approval_request_id=request.id,
            version_id=request.version_id,
            from_status=from_status,
            to_status=to_status,
            actor_id=actor.id,
            actor_role=actor.role,
            note=note,
        )
    )


def _lock_request(db: Session, request_id: str) -> ApprovalRequest | None:
    """Lock a request and reload it, so a cached status never overwrites a newer one.

    The task is always locked before its requests; a different order would deadlock.
    """
    task_id = db.scalar(select(ApprovalRequest.task_id).where(ApprovalRequest.id == request_id))
    if task_id is None:
        return None
    db.get(Task, task_id, with_for_update={"key_share": True}, populate_existing=True)
    return db.get(ApprovalRequest, request_id, with_for_update=True, populate_existing=True)


def create_asset_version_draft(
    db: Session,
    *,
    task: Task,
    approval_scope: str,
    artifact_uri: str,
    summary: str,
    actor: User,
) -> tuple[AssetVersion, ApprovalRequest]:
    """Create a new versioned asset and DRAFT approval request, superseding earlier ones."""
    validate_artifact_uri(artifact_uri, task.id)
    if db.scalar(select(AssetVersion.id).where(AssetVersion.artifact_uri == artifact_uri)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="artifact_uri already belongs to another version",
        )
    # One new version per task at a time. FOR NO KEY UPDATE: agent_runs already holds a FK lock here.
    db.refresh(task, with_for_update={"key_share": True})

    max_num = db.scalar(
        select(func.max(AssetVersion.version_number)).where(AssetVersion.task_id == task.id)
    )
    next_num = (max_num or 0) + 1
    version_id = f"{task.id[:8]}-v{next_num}"

    prior_requests = db.scalars(
        select(ApprovalRequest).where(
            ApprovalRequest.task_id == task.id,
            ApprovalRequest.approval_status.in_(SUPERSEDABLE),
        )
        .with_for_update()
    ).all()
    for prior in prior_requests:
        old_status = prior.approval_status
        prior.approval_status = ApprovalStatus.SUPERSEDED.value
        _add_history(
            db,
            request=prior,
            from_status=old_status,
            to_status=ApprovalStatus.SUPERSEDED.value,
            actor=actor,
            note=f"Superseded by new version {version_id}",
        )
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="APPROVAL_SUPERSEDED",
            resource_type="approval_request",
            resource_id=prior.id,
            detail=f"Superseded by {version_id}",
        )

    asset = AssetVersion(
        task_id=task.id,
        version_number=next_num,
        version_id=version_id,
        approval_scope=approval_scope,
        artifact_uri=artifact_uri,
        summary=summary,
        created_by_id=actor.id,
    )
    db.add(asset)
    db.flush()

    req = ApprovalRequest(
        task_id=task.id,
        asset_version_id=asset.id,
        version_id=version_id,
        approval_scope=approval_scope,
        approval_status=ApprovalStatus.DRAFT.value,
        submitted_by_id=actor.id,
    )
    db.add(req)
    db.flush()

    _add_history(
        db,
        request=req,
        from_status=None,
        to_status=ApprovalStatus.DRAFT.value,
        actor=actor,
        note="Created draft asset version",
    )
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="ASSET_VERSION_CREATED",
        resource_type="asset_version",
        resource_id=asset.version_id,
        detail=f"scope={approval_scope}",
    )
    task.status = TaskStatus.IN_PROGRESS.value
    db.commit()
    db.refresh(asset)
    db.refresh(req)
    return asset, req


# Videos edited by Agent C go to the Director only through Agent D's check (ADR-0013).
CHECKED_AGENT_CODES = {"video_editor"}
QC_PASS_VERDICTS = {"DAT", "CAN_NGUOI_XEM"}


def _refuse_submit(db: Session, req: ApprovalRequest, actor: User, reason: str) -> None:
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="UNAUTHORIZED_SUBMIT_ATTEMPT",
        resource_type="approval_request",
        resource_id=req.id,
        detail=reason,
    )
    db.commit()
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=reason)


def _check_submitter(db: Session, req: ApprovalRequest, task: Task | None, actor: User) -> bool:
    """Who may send this version to the Director. True when Agent D's report must match the seal."""
    checked = task is not None and task.assigned_agent_code in CHECKED_AGENT_CODES
    if actor.role == UserRole.QC_AGENT.value and not checked:
        _refuse_submit(db, req, actor, "Agent D only submits videos it has checked")
    if not checked or actor.role == UserRole.HUMAN_DIRECTOR.value:
        return False
    if actor.role != UserRole.QC_AGENT.value:
        _refuse_submit(db, req, actor, "Edited videos reach the Director only through Agent D's check")
    return True


def _require_matching_report(db: Session, req: ApprovalRequest, actor: User) -> None:
    from app.db.models import QcReport  # noqa: PLC0415 — keeps the engine free of a hard QC dependency

    report = db.scalar(
        select(QcReport)
        .where(QcReport.asset_version_id == req.asset_version_id)
        .order_by(QcReport.created_at.desc())
        .limit(1)
    )
    sealed = db.get(ArtifactChecksum, req.asset_version_id)
    if report is None or report.verdict not in QC_PASS_VERDICTS or report.outcome != "SUBMITTED":
        db.rollback()
        _refuse_submit(db, req, actor, "No passing Agent D report for this version")
    if sealed is None or sealed.sha256 != report.file_sha256:
        db.rollback()
        _refuse_submit(db, req, actor, "The file differs from the one Agent D checked")


def submit_for_review(
    db: Session,
    *,
    request_id: str,
    actor: User,
    note: str = "",
) -> ApprovalRequest:
    """Move a DRAFT approval request into IN_REVIEW (QC -> Director)."""
    req = _lock_request(db, request_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")

    if req.approval_status != ApprovalStatus.DRAFT.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only DRAFT requests can be submitted; current status is {req.approval_status}",
        )

    task = db.get(Task, req.task_id)
    needs_report = _check_submitter(db, req, task, actor)

    old_status = req.approval_status
    seal_artifact(db, db.get(AssetVersion, req.asset_version_id))
    if needs_report:
        db.flush()
        _require_matching_report(db, req, actor)
    req.approval_status = ApprovalStatus.IN_REVIEW.value

    if task is not None:
        task.status = TaskStatus.WAITING_APPROVAL.value

    _add_history(
        db,
        request=req,
        from_status=old_status,
        to_status=ApprovalStatus.IN_REVIEW.value,
        actor=actor,
        note=note or "Submitted to Director Approval Center",
    )
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="APPROVAL_SUBMITTED",
        resource_type="approval_request",
        resource_id=req.id,
        detail=f"version_id={req.version_id}",
    )
    db.commit()
    db.refresh(req)
    return req


def decide_approval(
    db: Session,
    *,
    request_id: str,
    decision: str,
    actor: User,
    note: str = "",
) -> ApprovalRequest:
    """Apply Human Director decision (APPROVED, REVISION_REQUIRED, REJECTED)."""
    if actor.role != UserRole.HUMAN_DIRECTOR.value:
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="UNAUTHORIZED_APPROVAL_ATTEMPT",
            resource_type="approval_request",
            resource_id=request_id,
            detail=f"Blocked non-director decision attempt: {decision}",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HUMAN_DIRECTOR can approve, reject, or request revision",
        )

    if decision not in DIRECTOR_DECISIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid decision '{decision}'",
        )

    req = _lock_request(db, request_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")

    if req.approval_status != ApprovalStatus.IN_REVIEW.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Request must be IN_REVIEW to decide; current status is {req.approval_status}",
        )

    if decision == ApprovalStatus.APPROVED.value:
        read_sealed_artifact(db, db.get(AssetVersion, req.asset_version_id), actor)

    old_status = req.approval_status
    req.approval_status = decision
    req.decision_note = note
    if decision == ApprovalStatus.APPROVED.value:
        req.approved_by_id = actor.id
        req.approved_at = datetime.now(timezone.utc)

    task = db.get(Task, req.task_id)
    if task is not None:
        if decision == ApprovalStatus.APPROVED.value:
            task.status = TaskStatus.DONE.value
        elif decision == ApprovalStatus.REVISION_REQUIRED.value:
            task.status = TaskStatus.REVISION_REQUIRED.value
        else:
            task.status = TaskStatus.REJECTED.value

    _add_history(
        db,
        request=req,
        from_status=old_status,
        to_status=decision,
        actor=actor,
        note=note,
    )
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action=f"APPROVAL_{decision}",
        resource_type="approval_request",
        resource_id=req.id,
        detail=f"version_id={req.version_id}, scope={req.approval_scope}",
    )
    db.commit()
    db.refresh(req)
    return req


def release_asset(
    db: Session,
    *,
    request_id: str,
    requested_scope: str,
    actor: User,
) -> ApprovalRequest:
    """Release an APPROVED asset strictly for its approved scope (fail-closed)."""
    if actor.role != UserRole.HUMAN_DIRECTOR.value:
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="UNAUTHORIZED_RELEASE_ATTEMPT",
            resource_type="approval_request",
            resource_id=request_id,
            detail=f"Blocked non-director release attempt for scope={requested_scope}",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HUMAN_DIRECTOR can release approved assets",
        )

    req = _lock_request(db, request_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")

    if req.approval_status != ApprovalStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Asset cannot be released unless APPROVED; current status is {req.approval_status}",
        )

    if req.approval_scope != requested_scope:
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="SCOPE_MISMATCH_BLOCKED",
            resource_type="approval_request",
            resource_id=req.id,
            detail=f"Approved scope '{req.approval_scope}' != requested '{requested_scope}'",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Scope mismatch: approved for '{req.approval_scope}', cannot release for '{requested_scope}'",
        )

    read_sealed_artifact(db, db.get(AssetVersion, req.asset_version_id), actor)

    old_status = req.approval_status
    req.approval_status = ApprovalStatus.RELEASED.value
    _add_history(
        db,
        request=req,
        from_status=old_status,
        to_status=ApprovalStatus.RELEASED.value,
        actor=actor,
        note=f"Released for scope={requested_scope}",
    )
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="ASSET_RELEASED",
        resource_type="approval_request",
        resource_id=req.id,
        detail=f"version_id={req.version_id}, scope={requested_scope}",
    )
    db.commit()
    db.refresh(req)
    return req
