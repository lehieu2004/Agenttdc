"""Run Agent A: collect from allowed sources, store originals, verify facts, and log the run."""
import json
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AgentRun, User, UserRole
from app.market.catalog import commodity_config, source_config
from app.market.fetcher import Fetched, Fetcher, FetchRefused, store_raw
from app.market.models import USABLE_TERMS, MarketCommodity, MarketFact, MarketSource
from app.market.readers.mxv import read_price_tape
from app.market.verification import Candidate, add_candidate

AGENT_CODE = "market_data_agent"
STALE_AFTER_DAYS = 5


def market_agent(db: Session) -> User:
    user = db.scalar(select(User).where(User.role == UserRole.MARKET_DATA_AGENT.value, User.is_active.is_(True)))
    if user is None:
        raise LookupError("Chưa có tài khoản Agent Dữ liệu thị trường. Chạy: python -m app.db.seed")
    return user


def _unit_by_mxv_code(db: Session) -> dict[str, tuple[str, str]]:
    result = {}
    for item in db.scalars(select(MarketCommodity).where(MarketCommodity.is_active.is_(True))):
        price = commodity_config(item).get("metrics", {}).get("settlement_price")
        if item.mxv_symbol and price:
            result[item.mxv_symbol] = (item.code, price["unit"])
    return result


def _read(db: Session, source: MarketSource, fetched: Fetched) -> list[Candidate]:
    reader = source_config(source).get("reader", "")
    if reader == "mxv_price_tape":
        return read_price_tape(fetched.content.decode("utf-8", errors="replace"), _unit_by_mxv_code(db))
    return []


def _save(db: Session, actor: User, source: MarketSource, fetched: Fetched, candidates_for) -> dict:
    raw, new_doc = store_raw(db, source=source, fetched=fetched)
    counts = {"new_document": new_doc, "facts_new": 0}
    for candidate in candidates_for(raw):
        fact, created = add_candidate(db, actor=actor, source=source, raw=raw, candidate=candidate)
        if created:
            counts["facts_new"] += 1
            counts[fact.status] = counts.get(fact.status, 0) + 1
    return counts


def collect(db: Session, fetcher: Fetcher | None = None, today: date | None = None) -> dict:
    """Collect every usable source that has an automatic reader. Safe to run twice."""
    actor = market_agent(db)
    fetcher = fetcher or Fetcher()
    today = today or datetime.now(timezone.utc).date()
    run = AgentRun(agent_code=AGENT_CODE, status="RUNNING", model_used="deterministic-local")
    db.add(run)
    db.commit()
    summary: dict = {"sources": {}, "warnings": []}
    for source in db.scalars(select(MarketSource).order_by(MarketSource.code)):
        config = source_config(source)
        if not config.get("reader"):
            continue
        if source.terms_status not in USABLE_TERMS:
            summary["sources"][source.code] = f"bỏ qua: điều khoản {source.terms_status}"
            continue
        for url in config.get("urls", []):
            try:
                fetched = fetcher.fetch(source, url)
            except FetchRefused as exc:
                summary["warnings"].append(str(exc))
                continue
            except Exception as exc:  # network errors must not stop the other sources
                summary["warnings"].append(f"{source.code}: không tải được {url} ({type(exc).__name__})")
                continue
            counts = _save(db, actor, source, fetched, lambda _raw, f=fetched, s=source: _read(db, s, f))
            summary["sources"][source.code] = counts

    summary["warnings"].extend(_stale_sources(db, today))
    run.status = "COMPLETED"
    run.output_summary = json.dumps(summary, ensure_ascii=False)[:4000]
    run.finished_at = datetime.now(timezone.utc)
    db.commit()
    return summary


def _stale_sources(db: Session, today: date) -> list[str]:
    """Daily price sources whose newest settlement is older than a few days."""
    warnings = []
    for code in db.scalars(select(MarketFact.source_code).where(MarketFact.metric == "settlement_price").distinct()):
        latest = db.scalar(
            select(MarketFact.period)
            .where(MarketFact.source_code == code, MarketFact.metric == "settlement_price")
            .order_by(MarketFact.period.desc())
            .limit(1)
        )
        if latest and (today - date.fromisoformat(latest[:10])).days > STALE_AFTER_DAYS:
            warnings.append(f"{code}: giá mới nhất là phiên {latest}, đã cũ hơn {STALE_AFTER_DAYS} ngày")
    return warnings


def import_document(
    db: Session, *, source_code: str, url: str, candidates: list[dict], fetcher: Fetcher | None = None
) -> dict:
    """Fetch one document from an allowed source and check numbers someone proposed from it.

    The proposer may be a person, a Claude schedule or the Claude API: the rules decide the status,
    and a number that is not written in the fetched document stays RAW.
    """
    actor = market_agent(db)
    source = db.scalar(select(MarketSource).where(MarketSource.code == source_code))
    if source is None:
        raise LookupError(f"Không có nguồn '{source_code}'")
    fetched = (fetcher or Fetcher()).fetch(source, url)
    allowed = {f.name for f in Candidate.__dataclass_fields__.values()}

    def build(_raw) -> list[Candidate]:
        result = []
        for row in candidates:
            data = {k: v for k, v in row.items() if k in allowed}
            for key in ("event_at", "published_at"):
                if isinstance(data.get(key), str):
                    data[key] = datetime.fromisoformat(data[key])
            result.append(Candidate(**data))
        return result

    return _save(db, actor, source, fetched, build)

