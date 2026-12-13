"""Agent E (learning agent, ADR-0014): its tables.

Kept forever (update and delete refused in code): feedback_points, style_rule_events, video_metrics,
channel_notes, learning_reports.

style_rules may change, but only through app.learning.rules.decide() (the Director) — any other change
is refused here, at flush time, because the row does not carry the one-off permit that decide() sets.
"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, event
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models import AppendOnlyError, _forbid, new_id, utcnow
from app.db.session import Base

# Rule kinds, statuses, scopes (values stored in the database).
DIEN_DAT, DUNG = "DIEN_DAT", "DUNG"
DE_XUAT, DA_XAC_NHAN, TU_CHOI, NGUNG_AP_DUNG = "DE_XUAT", "DA_XAC_NHAN", "TU_CHOI", "NGUNG_AP_DUNG"
LAU_DAI, RIENG_LOAI = "LAU_DAI", "RIENG_LOAI"


class FeedbackPoint(Base):
    """One edit idea taken out of one before/after pair (written by Agent E, never by the Director)."""

    __tablename__ = "feedback_points"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)  # e.g. CAN_SUA:<review id>
    source_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    content_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # script day or video
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # DIEN_DAT or DUNG
    topic: Mapped[str] = mapped_column(String(32), nullable=False)
    before_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    after_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)  # the idea, one sentence
    director_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    one_off: Mapped[bool] = mapped_column(default=False, nullable=False)
    source_at: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    extracted_by: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class StyleRule(Base):
    """A writing rule (DIEN_DAT) or an editing rule (DUNG). Only the Director changes its status."""

    __tablename__ = "style_rules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)  # DD-001, DG-001
    kind: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    example_before: Mapped[str] = mapped_column(Text, default="", nullable=False)
    example_after: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence_ids: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list of feedback_points
    scope: Mapped[str] = mapped_column(String(16), default=LAU_DAI, nullable=False)
    scope_detail: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    standard_change: Mapped[str] = mapped_column(Text, default="", nullable=False)  # DUNG: a number to change
    conflict_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    replaces_codes: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # monthly clean-up merges
    status: Mapped[str] = mapped_column(String(16), default=DE_XUAT, nullable=False, index=True)
    proposed_week: Mapped[str] = mapped_column(String(10), nullable=False, index=True)  # Monday of the week
    created_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    decided_by_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StyleRuleEvent(Base):
    """Every proposal and every decision on a rule, kept forever."""

    __tablename__ = "style_rule_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    rule_id: Mapped[str] = mapped_column(ForeignKey("style_rules.id"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(24), nullable=False)  # DE_XUAT, XAC_NHAN, SUA_VA_XAC_NHAN, TU_CHOI, NGUNG
    from_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    to_status: Mapped[str] = mapped_column(String(16), nullable=False)
    old_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    new_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)  # web, telegram, agent
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class VideoMetric(Base):
    """One snapshot of one posted video's numbers (TikTok file or YouTube's official reports)."""

    __tablename__ = "video_metrics"
    __table_args__ = (UniqueConstraint("platform", "post_id", "measured_on", name="uq_video_metric"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    platform: Mapped[str] = mapped_column(String(16), nullable=False)  # TIKTOK, YOUTUBE
    post_id: Mapped[str] = mapped_column(String(128), nullable=False)  # the platform's id or the link
    title: Mapped[str] = mapped_column(Text, default="", nullable=False)
    posted_on: Mapped[str] = mapped_column(String(10), default="", nullable=False)
    script_date: Mapped[str] = mapped_column(String(10), default="", nullable=False)  # our script, when known
    measured_on: Mapped[str] = mapped_column(String(10), nullable=False)
    views: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_watch_sec: Mapped[float | None] = mapped_column(nullable=True)
    completion_pct: Mapped[float | None] = mapped_column(nullable=True)
    likes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comments: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shares: Mapped[int | None] = mapped_column(Integer, nullable=True)
    new_followers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False)  # TEP_TAI_TAY, YOUTUBE_ANALYTICS
    source_file: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ChannelNote(Base):
    """What another channel does well, in our own words (method, never content)."""

    __tablename__ = "channel_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    channel: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    link: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sample_file: Mapped[str] = mapped_column(Text, default="", nullable=False)  # in VIDEO/Video mẫu/
    aspect: Mapped[str] = mapped_column(String(24), nullable=False)  # MO_DAU, CACH_KE, NHIP_DUNG, TRINH_BAY, KHAC
    observation: Mapped[str] = mapped_column(Text, nullable=False)
    measurements: Mapped[str] = mapped_column(Text, default="{}", nullable=False)  # JSON
    written_by: Mapped[str] = mapped_column(String(32), nullable=False)  # AGENT_E or DIRECTOR
    created_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class LearningReport(Base):
    """The weekly report as it was sent. A rerun of the same week adds a new row."""

    __tablename__ = "learning_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    week_start: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)  # JSON
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


for _model in (FeedbackPoint, StyleRuleEvent, VideoMetric, ChannelNote, LearningReport):
    event.listen(_model, "before_update", _forbid("update"))
    event.listen(_model, "before_delete", _forbid("delete"))

event.listen(StyleRule, "before_delete", _forbid("delete"))

PERMIT_ATTR = "_director_decision_permit"


def _rule_update_needs_permit(_mapper, _conn, target: StyleRule) -> None:
    """Refuse any change to a rule that did not come from rules.decide()."""
    permit = target.__dict__.pop(PERMIT_ATTR, None)
    if permit is not _PERMIT:
        raise AppendOnlyError("style_rules change only through the Director's decision")


class _Permit:
    """Held only by app.learning.rules."""


_PERMIT = _Permit()

event.listen(StyleRule, "before_update", _rule_update_needs_permit)
