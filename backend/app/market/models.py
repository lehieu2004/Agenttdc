"""Tables of the market data store (ADR-0010). Facts and insights live in separate tables."""
import uuid
from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    inspect,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class TermsStatus(StrEnum):
    """Whether a source's terms allow us to use it. Only the Director changes this."""

    NOT_CHECKED = "CHUA_KIEM_TRA"
    INTERNAL_ONLY = "DUOC_DUNG_NOI_BO"
    PUBLIC_OK = "DUOC_DANG_CONG_KHAI"
    FORBIDDEN = "CAM"


USABLE_TERMS = {TermsStatus.INTERNAL_ONLY.value, TermsStatus.PUBLIC_OK.value}


class FactStatus(StrEnum):
    RAW = "RAW"
    VERIFIED = "VERIFIED"
    APPROVED = "APPROVED"
    CONFLICT = "CONFLICT"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


CITABLE = {FactStatus.VERIFIED.value, FactStatus.APPROVED.value}


class AppendOnlyError(RuntimeError):
    """Raised when code tries to change a row the market store keeps forever."""


class MarketCommodity(Base):
    __tablename__ = "market_commodities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name_vi: Mapped[str] = mapped_column(String(128), nullable=False)
    group: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange_symbol: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    mxv_symbol: Mapped[str] = mapped_column(String(16), default="", nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MarketSource(Base):
    __tablename__ = "market_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    citation_name: Mapped[str] = mapped_column(String(128), nullable=False)
    domains: Mapped[str] = mapped_column(Text, default="", nullable=False)  # comma-separated
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    access_method: Mapped[str] = mapped_column(Text, default="", nullable=False)
    frequency: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    terms_status: Mapped[str] = mapped_column(
        String(32), default=TermsStatus.NOT_CHECKED.value, nullable=False
    )
    terms_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    terms_changed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    terms_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    config_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    def domain_list(self) -> list[str]:
        return [d.strip().lower() for d in self.domains.split(",") if d.strip()]


class MarketRawItem(Base):
    """One document as fetched. Kept forever, never changed."""

    __tablename__ = "market_raw_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    source_code: Mapped[str] = mapped_column(ForeignKey("market_sources.code"), nullable=False, index=True)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    storage_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    text_content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MarketFact(Base):
    """One number from one source. Only its status may change; a correction is a new row."""

    __tablename__ = "market_facts"
    __table_args__ = (
        UniqueConstraint(
            "source_code", "commodity_code", "metric", "period", "release", name="uq_market_fact_release"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    commodity_code: Mapped[str] = mapped_column(
        ForeignKey("market_commodities.code"), nullable=False, index=True
    )
    metric: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    value_text: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    period: Mapped[str] = mapped_column(String(32), nullable=False)  # what the number is about
    detail: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    release: Mapped[str] = mapped_column(String(64), nullable=False)  # which publication
    source_code: Mapped[str] = mapped_column(ForeignKey("market_sources.code"), nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    raw_item_id: Mapped[str] = mapped_column(ForeignKey("market_raw_items.id"), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    event_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default=FactStatus.RAW.value, nullable=False, index=True)
    status_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MarketFactEvent(Base):
    """Every status change of a fact. Kept forever, never changed."""

    __tablename__ = "market_fact_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    fact_id: Mapped[str] = mapped_column(ForeignKey("market_facts.id"), nullable=False, index=True)
    from_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    to_status: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    actor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MarketBulletin(Base):
    __tablename__ = "market_bulletins"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    week_start: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    fact_ids: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list
    approval_request_id: Mapped[str | None] = mapped_column(
        ForeignKey("approval_requests.id"), nullable=True
    )
    approval_synced: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MarketInsight(Base):
    """An interpretation by the agent. Never VERIFIED: DRAFT until the Director approves its bulletin."""

    __tablename__ = "market_insights"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    bulletin_id: Mapped[str] = mapped_column(ForeignKey("market_bulletins.id"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # highlight / risk / topic
    text: Mapped[str] = mapped_column(Text, nullable=False)
    fact_ids: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list
    status: Mapped[str] = mapped_column(String(16), default="DRAFT", nullable=False)
    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


# ---- Rows the store keeps forever -------------------------------------------------------------

def _forbid(action: str):
    def _listener(_mapper, _conn, target) -> None:
        raise AppendOnlyError(f"{type(target).__name__} is append-only; {action} is not allowed")

    return _listener


for _model in (MarketRawItem, MarketFactEvent):
    event.listen(_model, "before_update", _forbid("update"))
    event.listen(_model, "before_delete", _forbid("delete"))

event.listen(MarketFact, "before_delete", _forbid("delete"))

FACT_MUTABLE = {"status", "status_reason"}


@event.listens_for(MarketFact, "before_update")
def _facts_change_status_only(_mapper, _conn, target: MarketFact) -> None:
    state = inspect(target)
    changed = {a.key for a in state.attrs if a.history.has_changes()}
    if changed - FACT_MUTABLE:
        raise AppendOnlyError(
            f"A stored fact cannot change {sorted(changed - FACT_MUTABLE)}; add a new fact instead"
        )
