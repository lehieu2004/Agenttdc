"""Turn a candidate number into a stored fact and decide its status by fixed rules (PRD mục 4.3).

The agent proposes; this code decides. Nothing outside this module sets a fact to VERIFIED.
"""
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User, UserRole
from app.market.catalog import commodity_config
from app.market.models import (
    CITABLE,
    USABLE_TERMS,
    FactStatus,
    MarketCommodity,
    MarketFact,
    MarketFactEvent,
    MarketRawItem,
    MarketSource,
)
from app.services.audit_service import record_audit_log

RELATIVE_TOLERANCE = 0.0005  # two numbers within 0.05% are the same number
_SPACES = re.compile(r"\s+")


@dataclass
class Candidate:
    commodity_code: str
    metric: str
    value_text: str  # exactly as printed in the source, e.g. "2.927,00"
    unit: str
    period: str  # what the number is about, e.g. "2026-12-01" or "2026-11/K1"
    release: str  # which publication, e.g. the session date or report date
    excerpt: str  # text copied from the source that contains value_text
    detail: str = ""
    decimal: str | None = None  # "," for Vietnamese number format, "." for English
    event_at: datetime | None = None
    published_at: datetime | None = None


def parse_number(text: str, decimal: str | None = None) -> float:
    """Read a printed number. decimal="," for Vietnamese ('148.000' = 148000), "." for English.

    Without decimal, guess: '2.927,00' and '2,927.00' are clear; '148.000' alone is ambiguous,
    so readers of Vietnamese sources must pass decimal=",".
    """
    cleaned = text.strip().replace(" ", "").replace(" ", "")
    if decimal is not None:
        thousands = "." if decimal == "," else ","
        return float(cleaned.replace(thousands, "").replace(decimal, "."))
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        head, _, tail = cleaned.rpartition(",")
        cleaned = head.replace(",", "") + ("." if len(tail) != 3 else "") + tail
    elif cleaned.count(".") > 1:
        cleaned = cleaned.replace(".", "")
    return float(cleaned)


def _as_utc(value: datetime) -> datetime:
    """SQLite drops the time zone; stored times are always UTC."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def same_number(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 + RELATIVE_TOLERANCE * max(abs(a), abs(b))


def normalize(text: str) -> str:
    return _SPACES.sub(" ", text).strip()


def host_allowed(url: str, domains: list[str]) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and any(host == d or host.endswith("." + d) for d in domains)


def _require_agent(db: Session, actor: User) -> None:
    if actor.role != UserRole.MARKET_DATA_AGENT.value:
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="MARKET_FACT_WRITE_DENIED",
            resource_type="market_fact",
            resource_id="-",
            detail="Only the market data agent may add facts",
        )
        db.commit()
        raise PermissionError("Chỉ Agent Dữ liệu thị trường được thêm dữ kiện.")


def _set_status(db: Session, fact: MarketFact, status: FactStatus, reason: str, actor: User) -> None:
    if fact.status == status.value:
        return
    db.add(
        MarketFactEvent(
            fact_id=fact.id,
            from_status=fact.status,
            to_status=status.value,
            reason=reason,
            actor_id=actor.id,
            actor_role=actor.role,
        )
    )
    fact.status = status.value
    fact.status_reason = reason


def _citable_same_period(db: Session, fact: MarketFact, *, other_sources: bool) -> list[MarketFact]:
    query = select(MarketFact).where(
        MarketFact.commodity_code == fact.commodity_code,
        MarketFact.metric == fact.metric,
        MarketFact.period == fact.period,
        MarketFact.id != fact.id,
    )
    if other_sources:
        query = query.where(MarketFact.source_code != fact.source_code)
    return list(db.scalars(query))


def _first_failed_rule(
    db: Session, fact: MarketFact, source: MarketSource, commodity: MarketCommodity, raw: MarketRawItem
) -> tuple[FactStatus, str] | None:
    """Return (status, reason) for the first rule the fact breaks, or None if it passes them all."""
    metrics = commodity_config(commodity).get("metrics", {})
    if fact.metric not in metrics:
        return FactStatus.REJECTED, f"Mặt hàng {commodity.code} không theo dõi loại số liệu '{fact.metric}'"
    if fact.unit != metrics[fact.metric].get("unit"):
        return FactStatus.REJECTED, f"Sai đơn vị: '{fact.unit}', cấu hình là '{metrics[fact.metric].get('unit')}'"

    # Rule 1: the right source, with terms that allow use.
    if source.terms_status not in USABLE_TERMS:
        return FactStatus.RAW, f"Nguồn {source.code} có trạng thái điều khoản {source.terms_status}"
    if not host_allowed(fact.source_url, source.domain_list()):
        return FactStatus.RAW, "Đường dẫn không thuộc tên miền được phép của nguồn"

    # Rule 2: the number is written, word for word, in the stored source document.
    excerpt = normalize(fact.excerpt)
    if not excerpt or fact.value_text not in excerpt:
        return FactStatus.RAW, "Trích đoạn không chứa con số"
    if excerpt not in normalize(raw.text_content):
        return FactStatus.RAW, "Trích đoạn không có nguyên văn trong tài liệu gốc"

    # Rule 3: plausible against the previous number from the same source.
    limit = metrics[fact.metric].get("max_change_pct")
    if limit is not None:
        previous = db.scalar(
            select(MarketFact)
            .where(
                MarketFact.source_code == fact.source_code,
                MarketFact.commodity_code == fact.commodity_code,
                MarketFact.metric == fact.metric,
                MarketFact.period < fact.period,
                MarketFact.status.in_(CITABLE),
            )
            .order_by(MarketFact.period.desc())
            .limit(1)
        )
        if previous is not None and previous.value:
            change = abs(fact.value - previous.value) / abs(previous.value) * 100
            if change > limit:
                return FactStatus.RAW, (
                    f"Đổi {change:.1f}% so với kỳ {previous.period} (ngưỡng {limit}%), chờ người xem"
                )

    # Rule 4: a secondary source needs a primary source, or a second independent source, to agree.
    if not source.is_primary:
        others = [
            f
            for f in _citable_same_period(db, fact, other_sources=True)
            if f.status in CITABLE | {FactStatus.RAW.value} and same_number(f.value, fact.value)
        ]
        primary_codes = {
            s.code for s in db.scalars(select(MarketSource).where(MarketSource.is_primary.is_(True)))
        }
        if not any(f.source_code in primary_codes and f.status in CITABLE for f in others) and not any(
            f.source_code not in primary_codes for f in others
        ):
            return FactStatus.RAW, "Nguồn thứ cấp: chưa có nguồn gốc hoặc nguồn độc lập thứ hai khớp"
    return None


def add_candidate(
    db: Session, *, actor: User, source: MarketSource, raw: MarketRawItem, candidate: Candidate
) -> tuple[MarketFact, bool]:
    """Store a candidate as a fact and apply the rules. Returns (fact, created). Idempotent."""
    _require_agent(db, actor)
    if raw.source_code != source.code:
        raise ValueError("Tài liệu gốc không thuộc nguồn này")
    existing = db.scalar(
        select(MarketFact).where(
            MarketFact.source_code == source.code,
            MarketFact.commodity_code == candidate.commodity_code,
            MarketFact.metric == candidate.metric,
            MarketFact.period == candidate.period,
            MarketFact.release == candidate.release,
        )
    )
    if existing is not None:
        return existing, False

    commodity = db.scalar(select(MarketCommodity).where(MarketCommodity.code == candidate.commodity_code))
    if commodity is None:
        raise LookupError(f"Không có mặt hàng '{candidate.commodity_code}'")

    fact = MarketFact(
        commodity_code=candidate.commodity_code,
        metric=candidate.metric,
        value=parse_number(candidate.value_text, candidate.decimal),
        value_text=candidate.value_text.strip(),
        unit=candidate.unit,
        period=candidate.period,
        detail=candidate.detail,
        release=candidate.release,
        source_code=source.code,
        source_url=raw.url,
        raw_item_id=raw.id,
        excerpt=normalize(candidate.excerpt),
        event_at=candidate.event_at,
        published_at=candidate.published_at or raw.published_at or raw.collected_at,
        collected_at=raw.collected_at,
        status=FactStatus.RAW.value,
        created_by=actor.id,
    )
    db.add(fact)
    db.flush()
    db.add(
        MarketFactEvent(
            fact_id=fact.id,
            from_status=None,
            to_status=FactStatus.RAW.value,
            reason="Thu thập",
            actor_id=actor.id,
            actor_role=actor.role,
        )
    )

    failed = _first_failed_rule(db, fact, source, commodity, raw)
    if failed is not None:
        status, reason = failed
        if status != FactStatus.RAW:
            _set_status(db, fact, status, reason, actor)
        else:
            fact.status_reason = reason
        db.commit()
        return fact, True

    # A later publication from the same source replaces an earlier one for the same period.
    for older in _citable_same_period(db, fact, other_sources=False):
        if older.source_code != fact.source_code or older.status == FactStatus.SUPERSEDED.value:
            continue
        if _as_utc(older.published_at) <= _as_utc(fact.published_at):
            _set_status(db, older, FactStatus.SUPERSEDED, f"Thay bằng lần công bố {fact.release}", actor)
        else:
            _set_status(db, fact, FactStatus.SUPERSEDED, f"Đã có lần công bố mới hơn {older.release}", actor)
            db.commit()
            return fact, True

    # Two sources disagree: nobody may quote either until a person looks.
    conflicts = [
        f
        for f in _citable_same_period(db, fact, other_sources=True)
        if f.status in CITABLE | {FactStatus.CONFLICT.value} and not same_number(f.value, fact.value)
    ]
    if conflicts:
        names = ", ".join(sorted({f.source_code for f in conflicts}))
        _set_status(db, fact, FactStatus.CONFLICT, f"Lệch với {names}", actor)
        for other in conflicts:
            _set_status(db, other, FactStatus.CONFLICT, f"Lệch với {source.code}", actor)
        db.commit()
        return fact, True

    _set_status(db, fact, FactStatus.VERIFIED, "Đạt đủ quy tắc xác minh", actor)
    # A secondary number waiting for a second source becomes citable once this one agrees with it.
    for waiting in _citable_same_period(db, fact, other_sources=True):
        if waiting.status == FactStatus.RAW.value and same_number(waiting.value, fact.value):
            waiting_source = db.scalar(select(MarketSource).where(MarketSource.code == waiting.source_code))
            if waiting_source is not None and not waiting_source.is_primary and (
                waiting_source.terms_status in USABLE_TERMS
            ) and waiting.status_reason.startswith("Nguồn thứ cấp"):
                _set_status(db, waiting, FactStatus.VERIFIED, f"Khớp với {source.code}", actor)
    db.commit()
    return fact, True


def mark_approved(db: Session, *, fact: MarketFact, director: User, reason: str) -> None:
    """Used only when the Director approves a bulletin that quotes this fact."""
    if director.role != UserRole.HUMAN_DIRECTOR.value:
        raise PermissionError("Chỉ Human Director duyệt được dữ kiện.")
    if fact.status == FactStatus.VERIFIED.value:
        _set_status(db, fact, FactStatus.APPROVED, reason, director)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
