import uuid
from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class UserRole(StrEnum):
    HUMAN_DIRECTOR = "HUMAN_DIRECTOR"
    SYSTEM_ADMIN = "SYSTEM_ADMIN"
    AGENT_SERVICE = "AGENT_SERVICE"
    MARKET_DATA_AGENT = "MARKET_DATA_AGENT"  # Agent A, ADR-0010
    QC_AGENT = "QC_AGENT"  # Agent D, ADR-0013: may only move a checked video DRAFT → IN_REVIEW
    LEARNING_AGENT = "LEARNING_AGENT"  # Agent E, ADR-0014: may only PROPOSE style rules


class TaskStatus(StrEnum):
    TODO = "TODO"
    IN_PROGRESS = "IN_PROGRESS"
    QC_REVIEW = "QC_REVIEW"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    DONE = "DONE"
    REVISION_REQUIRED = "REVISION_REQUIRED"
    REJECTED = "REJECTED"


class ApprovalStatus(StrEnum):
    DRAFT = "DRAFT"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    REVISION_REQUIRED = "REVISION_REQUIRED"
    REJECTED = "REJECTED"
    RELEASED = "RELEASED"
    SUPERSEDED = "SUPERSEDED"


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class UserCredential(Base):
    __tablename__ = "user_credentials"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False, index=True)
    target_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=TaskStatus.TODO, nullable=False, index=True)
    created_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    assigned_agent_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AssetVersion(Base):
    __tablename__ = "asset_versions"
    __table_args__ = (
        UniqueConstraint("task_id", "version_number", name="uq_asset_task_version_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    version_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    approval_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ArtifactChecksum(Base):
    """SHA-256 of an asset's file, sealed when it is submitted for review."""

    __tablename__ = "artifact_checksums"

    asset_version_id: Mapped[str] = mapped_column(ForeignKey("asset_versions.id"), primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    asset_version_id: Mapped[str] = mapped_column(ForeignKey("asset_versions.id"), unique=True, nullable=False)
    version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    approval_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    approval_status: Mapped[str] = mapped_column(
        String(32), default=ApprovalStatus.DRAFT, nullable=False, index=True
    )
    submitted_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    approved_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    asset_version: Mapped[AssetVersion] = relationship("AssetVersion")


class ApprovalHistory(Base):
    __tablename__ = "approval_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    approval_request_id: Mapped[str] = mapped_column(ForeignKey("approval_requests.id"), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ScriptReview(Base):
    """The Director's decision on one exact version of a daily script."""

    __tablename__ = "script_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    script_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    script_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    decided_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ScriptVersion(Base):
    """The full text of one version of a daily script, kept forever (ADR-0011).

    Saved by code, never by the AI: when the Director decides on a version, when a version is sent
    on Telegram, and when the Director edits the words on the Google Sheet. Feeds Agent E.
    """

    __tablename__ = "script_versions"
    __table_args__ = (UniqueConstraint("script_date", "script_sha256", name="uq_script_version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    script_date: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    script_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    origin: Mapped[str] = mapped_column(String(16), nullable=False)  # AI or DIRECTOR_SHEET
    captured_on: Mapped[str] = mapped_column(String(16), nullable=False)  # REVIEW, SENT or SHEET
    title: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)  # JSON of the plan item
    previous_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    handbook_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AppendOnlyError(Exception):
    """A row that is kept forever was about to be changed or deleted."""


def _forbid(action: str):
    def _listener(_mapper, _conn, target) -> None:
        raise AppendOnlyError(f"{type(target).__name__} is append-only; {action} is not allowed")

    return _listener


event.listen(ScriptVersion, "before_update", _forbid("update"))
event.listen(ScriptVersion, "before_delete", _forbid("delete"))


class ContentInput(Base):
    """An idea or draft the Director sent for a week's scripts."""

    __tablename__ = "content_inputs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    week_start: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    role_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    can_approve: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    agent_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    model_used: Mapped[str] = mapped_column(String(64), default="deterministic-local", nullable=False)
    output_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class VideoEditRun(Base):
    """One edit of the Director's footage by Agent C, kept forever (ADR-0012).

    Holds the edit list and the measurements, so Agent E can compare videos approved at once with
    videos sent back. The decision itself stays in approval_history (joined by asset_version_id).
    """

    __tablename__ = "video_edit_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    folder_no: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    asset_version_id: Mapped[str | None] = mapped_column(ForeignKey("asset_versions.id"), nullable=True, index=True)
    script_date: Mapped[str] = mapped_column(String(10), nullable=False)
    script_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    standard_version: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # SUBMITTED or FAILED
    source_files: Mapped[str] = mapped_column(Text, nullable=False)  # JSON: name → sha256
    overrides: Mapped[str] = mapped_column(Text, default="{}", nullable=False)  # JSON
    edit_list: Mapped[str] = mapped_column(Text, default="{}", nullable=False)  # JSON
    metrics: Mapped[str] = mapped_column(Text, default="{}", nullable=False)  # JSON
    warnings: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON
    revision_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


event.listen(VideoEditRun, "before_update", _forbid("update"))
event.listen(VideoEditRun, "before_delete", _forbid("delete"))



# Market data store tables (ADR-0010) register on the same metadata.
from app.market import models as _market_models  # noqa: E402,F401


class QcReport(Base):
    """One check of one video by Agent D (ADR-0013), kept forever.

    A new check is a new row; the latest row is the one shown next to the approve button. Agent E
    joins it with approval_history (by asset_version_id) to see what the Director thought of it.
    """

    __tablename__ = "qc_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    asset_version_id: Mapped[str] = mapped_column(ForeignKey("asset_versions.id"), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), nullable=False, index=True)
    video_edit_run_id: Mapped[str | None] = mapped_column(ForeignKey("video_edit_runs.id"), nullable=True)
    file_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    script_date: Mapped[str] = mapped_column(String(10), default="", nullable=False)
    script_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    standard_version: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    rules_version: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    items: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list of checked items
    measurements: Mapped[str] = mapped_column(Text, default="{}", nullable=False)  # JSON
    verdict: Mapped[str] = mapped_column(String(16), nullable=False)  # DAT, CAN_NGUOI_XEM, CHUA_DAT
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)  # SUBMITTED, RETURNED, DIRECTOR_OVERRIDE, ERROR
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    checker: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


event.listen(QcReport, "before_update", _forbid("update"))
event.listen(QcReport, "before_delete", _forbid("delete"))


# Agent E tables (ADR-0014) register on the same metadata.
from app.learning import models as _learning_models  # noqa: E402,F401
