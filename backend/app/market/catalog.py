"""Load commodities and sources from the versioned config files into the database."""
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User, UserRole
from app.market.models import MarketCommodity, MarketSource, TermsStatus
from app.services.audit_service import record_audit_log

CONFIG_DIR = Path(__file__).resolve().parent / "config"


def _load(name: str, config_dir: Path | None = None) -> dict:
    return json.loads(((config_dir or CONFIG_DIR) / name).read_text(encoding="utf-8"))


def banned_phrases(config_dir: Path | None = None) -> list[str]:
    return [p.lower() for p in _load("banned_phrases.json", config_dir)["phrases"]]


def sync_catalog(db: Session, config_dir: Path | None = None) -> dict[str, int]:
    """Upsert commodities and sources. A source's terms status is set only when it is first created."""
    counts = {"commodities": 0, "sources": 0}
    for row in _load("commodities.json", config_dir)["commodities"]:
        item = db.scalar(select(MarketCommodity).where(MarketCommodity.code == row["code"]))
        if item is None:
            item = MarketCommodity(code=row["code"])
            db.add(item)
        item.name_vi = row["name_vi"]
        item.group = row["group"]
        item.exchange = row.get("exchange", "")
        item.exchange_symbol = row.get("exchange_symbol", "")
        item.mxv_symbol = row.get("mxv_symbol", "")
        item.is_active = bool(row.get("is_active", False))
        item.config_json = json.dumps(row, ensure_ascii=False)
        item.updated_at = datetime.now(timezone.utc)
        counts["commodities"] += 1

    for row in _load("sources.json", config_dir)["sources"]:
        source = db.scalar(select(MarketSource).where(MarketSource.code == row["code"]))
        if source is None:
            source = MarketSource(
                code=row["code"],
                terms_status=TermsStatus(row.get("terms_status", TermsStatus.NOT_CHECKED.value)).value,
                terms_note=row.get("terms_note", ""),
            )
            db.add(source)
        source.name = row["name"]
        source.citation_name = row["citation_name"]
        source.domains = ",".join(row.get("domains", []))
        source.is_primary = bool(row.get("is_primary", True))
        source.access_method = row.get("access_method", "")
        source.frequency = row.get("frequency", "")
        source.config_json = json.dumps(row, ensure_ascii=False)
        counts["sources"] += 1
    db.commit()
    return counts


def commodity_config(item: MarketCommodity) -> dict:
    return json.loads(item.config_json or "{}")


def source_config(source: MarketSource) -> dict:
    return json.loads(source.config_json or "{}")


def set_source_terms(db: Session, *, actor: User, code: str, terms_status: str, note: str) -> MarketSource:
    """Only the Human Director decides whether a source's terms allow us to use it."""
    if actor.role != UserRole.HUMAN_DIRECTOR.value:
        record_audit_log(
            db,
            actor_id=actor.id,
            actor_role=actor.role,
            action="MARKET_TERMS_CHANGE_DENIED",
            resource_type="market_source",
            resource_id=code,
            detail=f"Blocked attempt to set {terms_status}",
        )
        db.commit()
        raise PermissionError("Chỉ Human Director được đổi trạng thái điều khoản của nguồn.")
    status_value = TermsStatus(terms_status).value
    source = db.scalar(select(MarketSource).where(MarketSource.code == code))
    if source is None:
        raise LookupError(f"Không có nguồn '{code}'.")
    old = source.terms_status
    source.terms_status = status_value
    source.terms_note = note
    source.terms_changed_by = actor.id
    source.terms_changed_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action="MARKET_TERMS_CHANGED",
        resource_type="market_source",
        resource_id=code,
        detail=f"{old} -> {status_value}: {note}",
    )
    db.commit()
    return source
