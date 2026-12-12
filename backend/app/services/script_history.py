"""Agent B (content editor, ADR-0011): its history, its runs, and checks on its scripts.

- history(): the Director's edits as before/after pairs, the raw material for Agent E.
- record_sheet_edits(): the Director's own edits on the Google Sheet, saved as versions.
- record_run(): one line on the Dashboard for one run of a schedule.
- check_script(): what is wrong with a script before it is sent. Reads only.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Agent, AgentRun, ContentInput, Department, ScriptReview, ScriptVersion
from app.services.script_service import (
    REVISION_REQUIRED,
    find_item,
    is_day,
    load_plan,
    record_version,
    script_hash,
)

AGENT_CODE = "content_editor"
JOBS = ("tdc-goi-y-tuan", "tdc-kich-ban-tuan", "tdc-sua-kich-ban-moi-gio", "tdc-kich-ban-hang-ngay")
RUN_STATUSES = {"THANH_CONG": "SUCCESS", "LOI": "FAILED", "KHONG_CO_VIEC": "NO_WORK"}
MIN_WORDS, MAX_WORDS = 220, 270
WORDS_PER_SECOND = 2.9
UNVERIFIED_KEY = "chưa qua kho"
STORY_PLACEHOLDER = "[CHUYỆN CỦA BẠN"


# ---- Saying the same words ---------------------------------------------------------------------

def spoken_text(item: dict[str, Any]) -> str:
    lines = ((item.get("script") or {}).get("lines")) or []
    return "\n\n".join(str(line.get("say", "")) for line in lines)


def _same_words(a: str, b: str) -> bool:
    return re.sub(r"\s+", "", a) == re.sub(r"\s+", "", b)


def _sheet_sha256(text: str) -> str:
    import hashlib

    return hashlib.sha256(("sheet:" + re.sub(r"\s+", " ", text).strip()).encode()).hexdigest()


# ---- Director edits on the Google Sheet ---------------------------------------------------------

def sheet_day(value: str) -> str:
    """A day as the Sheet shows it (12/12/2026) or as stored (2026-12-12), as YYYY-MM-DD."""
    value = value.strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", value)
    if m:
        value = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return value


def record_sheet_edits(db: Session, rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Save the Director's Sheet edits. rows: [{"date", "text"}] read from column F (Lời thoại).

    A row counts as the Director's edit only if the plan's version was already sent (so the AI is
    not in the middle of writing it) and the text is not an older AI version left on the Sheet.
    """
    result = []
    for row in rows:
        day, text = sheet_day(str(row.get("date", ""))), str(row.get("text", ""))
        if not is_day(day) or not text.strip():
            continue
        plan = load_plan(day[:7])
        item = find_item(plan, day)
        if item is None or not item.get("script"):
            result.append({"date": day, "result": "KHONG_CO_KICH_BAN"})
            continue
        if _same_words(text, spoken_text(item)):
            continue
        current = script_hash(item)
        if item.get("notified_sha256") != current:
            result.append({"date": day, "result": "AI_DANG_VIET"})  # leave it to the run writing it
            continue
        older = db.scalars(select(ScriptVersion).where(ScriptVersion.script_date == day)).all()
        if any(v.origin == "AI" and _same_words(text, spoken_text(json.loads(v.content))) for v in older):
            result.append({"date": day, "result": "SHEET_CU"})  # the Sheet is behind: copy the plan to it
            continue
        record_version(db, item, captured_on="SENT", sha256=current)  # the version the Director changed
        sheet_item = {"date": day, "title": item.get("title", ""), "sheet_text": text}
        record_version(
            db,
            sheet_item,
            captured_on="SHEET",
            sha256=_sheet_sha256(text),
            origin="DIRECTOR_SHEET",
            previous_sha256=current,
        )
        result.append({"date": day, "result": "DIRECTOR_DA_SUA", "text": text})
    db.commit()
    return result


# ---- Before/after pairs for Agent E -------------------------------------------------------------

def _version_out(v: ScriptVersion | None) -> dict[str, Any] | None:
    if v is None:
        return None
    content = json.loads(v.content)
    return {
        "sha256": v.script_sha256,
        "origin": v.origin,
        "saved_at": v.created_at.isoformat(timespec="seconds"),
        "title": v.title,
        "text": content.get("sheet_text") or spoken_text(content),
        "item": content,
    }


def _at(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def history(db: Session, since: str) -> list[dict[str, Any]]:
    """Every change the Director asked for or made since a day, as before/after pairs."""
    versions = db.scalars(
        select(ScriptVersion).where(ScriptVersion.script_date >= since).order_by(ScriptVersion.created_at)
    ).all()
    by_day: dict[str, list[ScriptVersion]] = {}
    for v in versions:
        by_day.setdefault(v.script_date, []).append(v)

    def find(day: str, sha256: str | None) -> ScriptVersion | None:
        return next((v for v in by_day.get(day, []) if v.script_sha256 == sha256), None)

    def next_after(day: str, when: datetime, other_than: str) -> ScriptVersion | None:
        return next(
            (v for v in by_day.get(day, []) if _at(v.created_at) >= _at(when) and v.script_sha256 != other_than),
            None,
        )

    pairs: list[dict[str, Any]] = []
    reviews = db.scalars(
        select(ScriptReview)
        .where(ScriptReview.script_date >= since, ScriptReview.status == REVISION_REQUIRED)
        .order_by(ScriptReview.created_at)
    ).all()
    for r in reviews:
        pairs.append({
            "kind": "CAN_SUA",
            "date": r.script_date,
            "at": _at(r.created_at).isoformat(timespec="seconds"),
            "channel": r.channel,
            "note": r.note,
            "before": _version_out(find(r.script_date, r.script_sha256)),
            "after": _version_out(next_after(r.script_date, r.created_at, r.script_sha256)),
        })
    for v in versions:
        if v.origin == "DIRECTOR_SHEET":
            pairs.append({
                "kind": "SUA_TREN_SHEET",
                "date": v.script_date,
                "at": _at(v.created_at).isoformat(timespec="seconds"),
                "channel": "sheet",
                "note": "",
                "before": _version_out(find(v.script_date, v.previous_sha256)),
                "after": _version_out(v),
            })
    seen_drafts: set[str] = set()
    for v in versions:
        ids = json.loads(v.content).get("draft_input_ids") or []
        if v.origin != "AI" or not ids or v.script_date in seen_drafts:
            continue
        seen_drafts.add(v.script_date)  # the first polished version; later ones are revisions
        drafts = db.scalars(select(ContentInput).where(ContentInput.id.in_([str(i) for i in ids]))).all()
        pairs.append({
            "kind": "CHUOT_BAN_NHAP",
            "date": v.script_date,
            "at": _at(v.created_at).isoformat(timespec="seconds"),
            "channel": "telegram",
            "note": "",
            "before": {"drafts": [
                {"id": d.id, "received_at": d.received_at.isoformat(timespec="minutes"), "text": d.text}
                for d in sorted(drafts, key=lambda d: d.received_at)
            ]},
            "after": _version_out(v),
        })
    return sorted(pairs, key=lambda p: (p["date"], p["at"]))


# ---- Runs on the Dashboard ----------------------------------------------------------------------

def record_run(db: Session, *, job: str, status: str, summary: str) -> AgentRun:
    """One run of one of Agent B's schedules. Writes nothing else."""
    if job not in JOBS:
        raise ValueError(f"Unknown schedule '{job}'")
    if status not in RUN_STATUSES:
        raise ValueError(f"Unknown status '{status}'")
    if db.scalar(select(Agent).where(Agent.code == AGENT_CODE)) is None:  # same row as seed.py
        dept = db.scalar(select(Department).where(Department.code == "MEDIA"))
        db.add(Agent(
            code=AGENT_CODE,
            name="Agent Biên tập nội dung (Agent B)",
            department_id=dept.id if dept else None,
            role_description="Ý tưởng tuần và kịch bản video; không tự duyệt (ADR-0011)",
            can_approve=False,
        ))
    now = datetime.now(timezone.utc)
    run = AgentRun(
        agent_code=AGENT_CODE,
        status=RUN_STATUSES[status],
        model_used="claude-app-schedule",
        output_summary=f"[{job}] {summary.strip()[:2000]}",
        started_at=now,
        finished_at=now,
    )
    db.add(run)
    db.commit()
    return run


# ---- Checks before sending ----------------------------------------------------------------------

def banned_phrases(path: str | None = None) -> list[str]:
    """Phrases in quotes under the handbook's "Câu cấm" heading."""
    try:
        text = Path(path or settings.content_handbook_path).read_text(encoding="utf-8")
    except OSError:
        return []
    section = re.search(r"^##[^\n]*Câu cấm[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return re.findall(r'^\s*-\s*"([^"]+)"', section.group(1), re.M) if section else []


def check_script(db: Session | None, day: str) -> dict[str, Any]:
    """Problems with one day's script. Reads only; never changes the script."""
    item = find_item(load_plan(day[:7]), day)
    if item is None or not item.get("script"):
        return {"date": day, "ok": False, "problems": ["Ngày này chưa có kịch bản."]}
    problems: list[str] = []
    notes: list[str] = []
    said = spoken_text(item)
    words = len(said.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        problems.append(f"Lời thoại có {words} tiếng, cần {MIN_WORDS}-{MAX_WORDS}.")
    expected = round(words / WORDS_PER_SECOND)
    duration = (item.get("script") or {}).get("duration_sec")
    if not isinstance(duration, (int, float)) or abs(duration - expected) > 3:
        problems.append(f"duration_sec là {duration}, theo số tiếng phải khoảng {expected}.")
    if expected <= 60:
        problems.append("Video phải dài hơn 60 giây.")

    missing = str((item.get("score") or {}).get("missing", ""))
    sources = item.get("sources") or []
    if any(s.get(UNVERIFIED_KEY) for s in sources if isinstance(s, dict)) and UNVERIFIED_KEY not in missing:
        problems.append("Có số liệu chưa qua kho nhưng phần cần bổ sung chưa có cảnh báo ⚠️.")
    fact_ids = [str(s["fact_id"]) for s in sources if isinstance(s, dict) and s.get("fact_id")]
    if fact_ids:
        problems += _check_facts(db, fact_ids)

    lowered = said.lower()
    for phrase in banned_phrases():
        if phrase.lower() in lowered:
            problems.append(f'Có câu cấm: "{phrase}".')
    if STORY_PLACEHOLDER in said:
        notes.append("Còn chỗ cần chuyện thật của Director.")
        if "CHUYỆN" not in missing.upper():
            problems.append("Có chỗ [CHUYỆN CỦA BẠN] nhưng phần cần bổ sung chưa nhắc.")
    return {"date": day, "ok": not problems, "words": words, "expected_duration_sec": expected,
            "problems": problems, "notes": notes}


def _check_facts(db: Session | None, fact_ids: list[str]) -> list[str]:
    if db is None:
        return ["Không đọc được kho số liệu để kiểm tra mã dữ kiện."]
    from app.market.query import citable_facts, short_id

    citable = {f["id"]: f for f in citable_facts(db)}  # keyed by the short id the store prints
    problems = []
    for fid in fact_ids:
        fact = citable.get(short_id(fid))
        if fact is None:
            problems.append(f"Mã dữ kiện {fid} không có trong kho đã xác minh.")
        elif fact.get("internal_only"):
            problems.append(f"Mã dữ kiện {fid} chỉ dùng nội bộ, không được đưa vào video.")
    return problems
