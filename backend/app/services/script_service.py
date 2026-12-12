"""Daily video scripts and the Director's decision on each.

Scripts live in the month plan file, which the AI writes. Decisions live in the database and are
tied to the script's hash, so the AI cannot approve a script, and changing one voids its approval.
"""
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import ContentInput, ScriptReview, ScriptVersion, User, UserRole
from app.services.audit_service import record_audit_log

APPROVED = "APPROVED"
REVISION_REQUIRED = "REVISION_REQUIRED"
SHORT_HASH = 16  # hash prefix used in Telegram buttons, which allow 64 bytes
WEEK_CUTOFF_HOUR = 18  # Sunday 18:00: the week's scripts get written


class ScriptReviewError(Exception):
    """A decision that cannot be recorded."""


def plan_path(month: str) -> Path:
    return Path(settings.content_plan_dir) / f"{month}.json"


def load_plan(month: str) -> dict[str, Any] | None:
    """Return the month plan, or None if there is none. Raises OSError or ValueError if unreadable."""
    path = plan_path(month)
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else None


def find_item(plan: dict[str, Any] | None, day: str) -> dict[str, Any] | None:
    return next((i for i in (plan or {}).get("items", []) if i.get("date") == day), None)


def script_hash(item: dict[str, Any]) -> str:
    content = json.dumps([item["title"], item["script"]], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


# Fields that say when or how a version was sent or judged, not what it says.
VOLATILE_FIELDS = {"notified_at", "notified_sha256", "review", "script_sha256"}


def handbook_sha256() -> str | None:
    """Hash of the editing handbook the schedules follow, if it exists."""
    path = Path(settings.content_handbook_path)
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def record_version(
    db: Session,
    item: dict[str, Any],
    *,
    captured_on: str,
    sha256: str | None = None,
    origin: str = "AI",
    previous_sha256: str | None = None,
) -> bool:
    """Keep the full text of a script version, once. True if it was new. The caller commits."""
    sha256 = sha256 or script_hash(item)
    day = item["date"]
    exists = db.scalar(
        select(ScriptVersion.id).where(ScriptVersion.script_date == day, ScriptVersion.script_sha256 == sha256)
    )
    if exists or any(
        isinstance(o, ScriptVersion) and (o.script_date, o.script_sha256) == (day, sha256) for o in db.new
    ):
        return False
    content = {k: v for k, v in item.items() if k not in VOLATILE_FIELDS}
    db.add(
        ScriptVersion(
            script_date=day,
            script_sha256=sha256,
            origin=origin,
            captured_on=captured_on,
            title=str(item.get("title", "")),
            content=json.dumps(content, ensure_ascii=False),
            previous_sha256=previous_sha256,
            handbook_sha256=handbook_sha256(),
        )
    )
    return True


def latest_review(db: Session, day: str, sha256: str) -> ScriptReview | None:
    return db.scalar(
        select(ScriptReview)
        .where(ScriptReview.script_date == day, ScriptReview.script_sha256 == sha256)
        .order_by(ScriptReview.created_at.desc())
        .limit(1)
    )


def add_reviews(db: Session, plan: dict[str, Any]) -> dict[str, Any]:
    """Add each script's hash and current decision to the plan."""
    for item in plan.get("items", []):
        if not item.get("script"):
            continue
        sha256 = script_hash(item)
        review = latest_review(db, item["date"], sha256)
        item["script_sha256"] = sha256
        item["review"] = {"status": review.status, "note": review.note, "channel": review.channel} if review else None
    return plan


def review_script(
    db: Session, *, actor: User, day: str, sha256: str, status: str, channel: str, note: str = ""
) -> dict[str, Any]:
    """Record the Director's decision on exactly the script they read. Returns its plan item."""
    if actor.role != UserRole.HUMAN_DIRECTOR.value:
        raise ScriptReviewError("Only HUMAN_DIRECTOR can review scripts")
    note = note.strip()
    if status not in (APPROVED, REVISION_REQUIRED):
        raise ScriptReviewError("Unknown decision")
    if status == REVISION_REQUIRED and not note:
        raise ScriptReviewError("A revision note is required")

    item = find_item(load_plan(day[:7]), day)
    if item is None or not item.get("script"):
        raise ScriptReviewError("Script not found")
    current = script_hash(item)
    if len(sha256) < SHORT_HASH or not current.startswith(sha256):
        raise ScriptReviewError("Script changed since it was read")

    # The exact words the Director judged, saved in the same commit as the decision (ADR-0011).
    is_new_version = record_version(db, item, captured_on="REVIEW", sha256=current)
    previous = latest_review(db, day, current)
    if previous and (previous.status, previous.note) == (status, note):
        if is_new_version:
            db.commit()
        return item  # pressed twice
    db.add(
        ScriptReview(
            script_date=day, script_sha256=current, status=status, note=note, channel=channel, decided_by=actor.id
        )
    )
    record_audit_log(
        db,
        actor_id=actor.id,
        actor_role=actor.role,
        action=f"SCRIPT_{status}",
        resource_type="script",
        resource_id=day,
        detail=f"via {channel}, sha256 {current}",
    )
    db.commit()
    return item


def scripts_to_rewrite(db: Session, today: date, days_back: int = 7) -> list[dict[str, str]]:
    """Recent scripts whose current text the Director asked to change."""
    oldest = (today - timedelta(days=days_back)).isoformat()
    result = []
    for month in sorted({oldest[:7], today.isoformat()[:7], (today + timedelta(days=31)).isoformat()[:7]}):
        plan = load_plan(month)
        for item in add_reviews(db, plan)["items"] if plan else []:
            review = item.get("review")
            if item["date"] >= oldest and review and review["status"] == REVISION_REQUIRED:
                result.append({"date": item["date"], "title": item["title"], "note": review["note"]})
    return result


def target_week(now: datetime) -> date:
    """The Monday of the week an idea sent now is for: next week, until Sunday 18:00."""
    monday = now.date() + timedelta(days=7 - now.weekday())
    if now.weekday() == 6 and now.hour >= WEEK_CUTOFF_HOUR:
        monday += timedelta(days=7)
    return monday


def week_days(monday: date) -> list[str]:
    return [(monday + timedelta(days=i)).isoformat() for i in range(7)]


def save_input(db: Session, text: str, received_at: datetime, channel: str) -> date:
    """Keep the Director's idea for the week it is meant for, and return that week."""
    week = target_week(received_at)
    db.add(ContentInput(week_start=week.isoformat(), text=text, channel=channel, received_at=received_at))
    db.commit()
    return week


def inputs_for_week(db: Session, monday: date) -> list[dict[str, str]]:
    rows = db.scalars(
        select(ContentInput).where(ContentInput.week_start == monday.isoformat()).order_by(ContentInput.received_at)
    )
    return [{"id": r.id, "received_at": r.received_at.isoformat(timespec="minutes"), "text": r.text} for r in rows]


def is_day(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True
