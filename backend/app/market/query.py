"""What Agent B (and anyone else) may quote: VERIFIED or APPROVED facts, with a ready citation."""
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.market.models import CITABLE, FactStatus, MarketCommodity, MarketFact, MarketSource, TermsStatus

VN = ZoneInfo("Asia/Ho_Chi_Minh")


def short_id(fact_id: str) -> str:
    return fact_id[:8]


def citation(fact: MarketFact, source: MarketSource) -> str:
    period = fact.period
    if len(period) == 10 and period[4] == "-":
        period = datetime.fromisoformat(period).strftime("%d/%m/%Y")
    detail = f", {fact.detail}" if fact.detail else ""
    return f"theo {source.citation_name}{detail}, {period}"


def fact_row(fact: MarketFact, source: MarketSource, commodity: MarketCommodity) -> dict:
    internal_only = source.terms_status != TermsStatus.PUBLIC_OK.value
    row = {
        "id": short_id(fact.id),
        "commodity": fact.commodity_code,
        "commodity_name": commodity.name_vi,
        "metric": fact.metric,
        "value": fact.value,
        "value_text": fact.value_text,
        "unit": fact.unit,
        "period": fact.period,
        "detail": fact.detail,
        "source": source.code,
        "url": fact.source_url,
        "published_at": fact.published_at.astimezone(VN).isoformat(timespec="minutes"),
        "collected_at": fact.collected_at.astimezone(VN).isoformat(timespec="minutes"),
        "status": fact.status,
        "citation": citation(fact, source),
        "internal_only": internal_only,
    }
    if internal_only:
        row["warning"] = "Nguồn chỉ được dùng nội bộ: không đưa con số này vào video."
    return row


def citable_facts(
    db: Session, *, commodity: str | None = None, metric: str | None = None, since: str | None = None
) -> list[dict]:
    query = (
        select(MarketFact, MarketSource, MarketCommodity)
        .join(MarketSource, MarketSource.code == MarketFact.source_code)
        .join(MarketCommodity, MarketCommodity.code == MarketFact.commodity_code)
        .where(MarketFact.status.in_(CITABLE))
        .order_by(MarketFact.commodity_code, MarketFact.metric, MarketFact.period.desc())
    )
    if commodity:
        query = query.where(MarketFact.commodity_code == commodity.upper())
    if metric:
        query = query.where(MarketFact.metric == metric)
    if since:
        query = query.where(MarketFact.period >= since)
    return [fact_row(f, s, c) for f, s, c in db.execute(query)]


def facts_needing_attention(db: Session) -> list[dict]:
    """CONFLICT facts, and RAW facts with the reason they are not yet citable."""
    rows = []
    query = (
        select(MarketFact, MarketSource, MarketCommodity)
        .join(MarketSource, MarketSource.code == MarketFact.source_code)
        .join(MarketCommodity, MarketCommodity.code == MarketFact.commodity_code)
        .where(MarketFact.status.in_([FactStatus.CONFLICT.value, FactStatus.RAW.value]))
        .order_by(MarketFact.period.desc())
    )
    for f, s, c in db.execute(query):
        row = fact_row(f, s, c)
        row["reason"] = f.status_reason
        rows.append(row)
    return rows
