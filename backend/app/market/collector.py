"""Run Agent A: collect from allowed sources, store originals, verify facts, and log the run."""
import json
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AgentRun, User, UserRole
from app.market.catalog import commodity_config, source_config
from app.market.fetcher import Fetched, Fetcher, FetchRefused, store_raw
from app.market.models import USABLE_TERMS, MarketCommodity, MarketFact, MarketRawItem, MarketSource
from app.market.readers.customs import read_table as read_customs_table
from app.market.readers.customs import targets as customs_targets
from app.market.readers.ico import read_icip
from app.market.readers.mxv import VN, read_price_tape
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


def _active_metrics(db: Session) -> dict[str, tuple[MarketCommodity, dict]]:
    return {
        item.code: (item, commodity_config(item))
        for item in db.scalars(select(MarketCommodity).where(MarketCommodity.is_active.is_(True)))
    }


def _read(db: Session, source: MarketSource, fetched: Fetched, raw: MarketRawItem) -> list[Candidate]:
    """Turn one stored document into candidate facts, by the source's reader."""
    reader = source_config(source).get("reader", "")
    active = _active_metrics(db)
    if reader == "mxv_price_tape":
        return read_price_tape(fetched.content.decode("utf-8", errors="replace"), _unit_by_mxv_code(db))
    if reader == "ico_icip":
        coffee = active.get("COFFEE")
        return read_icip(raw.text_content, "COFFEE", set(coffee[1].get("metrics", {}))) if coffee else []
    if reader == "vn_customs_periodic":
        names = {cfg["customs_name"]: code for code, (_, cfg) in active.items() if cfg.get("customs_name")}
        return read_customs_table(raw.text_content, names, release=fetched.url.rsplit("/", 1)[-1].lower())
    return []


def _documents(db: Session, source: MarketSource, fetcher: Fetcher, today: date) -> list[tuple[str, datetime | None]]:
    """URLs to fetch for a source: fixed ones from config, plus files found by trying known names."""
    config = source_config(source)
    found: list[tuple[str, datetime | None]] = [(url, None) for url in config.get("urls", [])]
    if config.get("reader") == "vn_customs_periodic":
        done = set(db.scalars(select(MarketFact.period).where(MarketFact.source_code == source.code).distinct()))
        for target in customs_targets(today, done):
            for url, upload_day in target.urls:
                if fetcher.exists(source, url):
                    found.append((url, datetime.combine(upload_day, datetime.min.time(), VN)))
                    break
    return found


def _save(
    db: Session, actor: User, source: MarketSource, fetched: Fetched, candidates_for,
    published_at: datetime | None = None,
) -> dict:
    raw, new_doc = store_raw(db, source=source, fetched=fetched, published_at=published_at)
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
    for source in db.scalars(select(MarketSource).order_by(MarketSource.code)).all():
        config = source_config(source)
        if not config.get("reader"):
            continue
        if source.terms_status not in USABLE_TERMS:
            summary["sources"][source.code] = f"bỏ qua: điều khoản {source.terms_status}"
            continue
        totals: dict = {"documents": 0, "new_documents": 0, "facts_new": 0}
        try:
            documents = _documents(db, source, fetcher, today)
        except FetchRefused as exc:
            summary["warnings"].append(str(exc))
            documents = []
        for url, published_at in documents:
            try:
                fetched = fetcher.fetch(source, url)
            except FetchRefused as exc:
                summary["warnings"].append(str(exc))
                continue
            except Exception as exc:  # network errors must not stop the other sources
                summary["warnings"].append(f"{source.code}: không tải được {url} ({type(exc).__name__})")
                continue
            counts = _save(
                db, actor, source, fetched,
                lambda raw, f=fetched, s=source: _read(db, s, f, raw),
                published_at=published_at,
            )
            totals["documents"] += 1
            totals["new_documents"] += int(counts.pop("new_document"))
            for key, value in counts.items():
                totals[key] = totals.get(key, 0) + value
        summary["sources"][source.code] = totals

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

    counts = _save(db, actor, source, fetched, build)
    counts["new_document"] = bool(counts["new_document"])
    return counts

