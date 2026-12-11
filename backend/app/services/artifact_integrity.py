"""Bind each approval to the exact bytes the Human Director reviewed."""
import hashlib

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import ArtifactChecksum, AssetVersion, User
from app.services.audit_service import record_audit_log
from app.services.storage_service import read_media_artifact


def validate_artifact_uri(uri: str, task_id: str) -> None:
    """Only accept artifacts stored in this system under the task's own folder."""
    allowed = (f"s3://{settings.s3_bucket}/media/{task_id}/", f"local://media/{task_id}/")
    has_unsafe_parts = "\\" in uri or any(p in ("", ".", "..") for p in uri.split("://")[-1].split("/"))
    if not uri.startswith(allowed) or has_unsafe_parts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="artifact_uri must point inside this task's media folder",
        )


def _read(asset: AssetVersion) -> bytes:
    try:
        return read_media_artifact(asset.artifact_uri)
    except (BotoCoreError, ClientError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Artifact file is missing or unreadable",
        ) from exc


def seal_artifact(db: Session, asset: AssetVersion) -> None:
    """Record the checksum of the file being submitted for review."""
    digest = hashlib.sha256(_read(asset)).hexdigest()
    db.add(ArtifactChecksum(asset_version_id=asset.id, sha256=digest))


def read_sealed_artifact(db: Session, asset: AssetVersion, actor: User) -> bytes:
    """Return the file only if it still matches its sealed checksum (fail-closed)."""
    data = _read(asset)
    sealed = db.get(ArtifactChecksum, asset.id)
    if sealed is not None and sealed.sha256 == hashlib.sha256(data).hexdigest():
        return data

    reason = "no checksum recorded" if sealed is None else "file differs from the reviewed one"
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="ARTIFACT_INTEGRITY_FAILED",
        resource_type="asset_version",
        resource_id=asset.version_id,
        detail=reason,
    )
    db.commit()
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Artifact integrity check failed: {reason}. Produce a new version.",
    )
