"""Agent E: the style rule store (ADR-0014).

Rules held by code, not by prompts:
- Only the learning agent (role LEARNING_AGENT) proposes; a proposal needs ≥ 2 edit ideas from ≥ 2
  different scripts or videos, none of them a one-off request, and at most 5 proposals a week.
- Only the Director (role HUMAN_DIRECTOR) confirms, rejects, rewords or retires a rule. Anyone else
  is refused and the attempt is written to audit_logs. The row itself refuses any change that did not
  come from decide() (see models._rule_update_needs_permit).
- Confirmed rules are copied by code between two markers in the editing handbook (writing rules)
  and the editing standard (editing rules), so Agent B's schedules read them with no change.
"""
import json
import logging
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import User, UserRole
from app.learning import models as lm
from app.learning.models import (
    DA_XAC_NHAN,
    DE_XUAT,
    DIEN_DAT,
    DUNG,
    LAU_DAI,
    NGUNG_AP_DUNG,
    RIENG_LOAI,
    TU_CHOI,
    FeedbackPoint,
    StyleRule,
    StyleRuleEvent,
)
from app.services.audit_service import record_audit_log

logger = logging.getLogger(__name__)

MAX_PER_WEEK = 5
MIN_POINTS = 2
MIN_CONTENTS = 2
FULL_AT = 40  # "kho sắp đầy" above this many confirmed rules of one kind
MAX_TEXT = 300

XAC_NHAN, SUA_VA_XAC_NHAN, TU_CHOI_ACTION, NGUNG = "XAC_NHAN", "SUA_VA_XAC_NHAN", "TU_CHOI", "NGUNG"
ACTIONS = {XAC_NHAN: (DE_XUAT, DA_XAC_NHAN), SUA_VA_XAC_NHAN: (DE_XUAT, DA_XAC_NHAN),
           TU_CHOI_ACTION: (DE_XUAT, TU_CHOI), NGUNG: (DA_XAC_NHAN, NGUNG_AP_DUNG)}
KIND_PREFIX = {DIEN_DAT: "DD", DUNG: "DG"}
KIND_NAME = {DIEN_DAT: "diễn đạt", DUNG: "dựng"}

MARK_START = "<!-- QUY-TAC-TU-DONG: BAT-DAU"
MARK_END = "<!-- QUY-TAC-TU-DONG: KET-THUC -->"
VN = ZoneInfo("Asia/Ho_Chi_Minh")


class RuleError(Exception):
    """Refused; the message is for the Director, in Vietnamese."""


def week_monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def today_vn() -> date:
    return datetime.now(VN).date()


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _deny(db: Session, actor: User, action: str, rule_id: str, why: str) -> None:
    record_audit_log(db, actor_id=actor.id, actor_role=actor.role, action=action,
                     resource_type="style_rule", resource_id=rule_id or "-", detail=why)
    db.commit()


def _next_code(db: Session, kind: str) -> str:
    prefix = KIND_PREFIX[kind]
    codes = db.scalars(select(StyleRule.code).where(StyleRule.kind == kind)).all()
    n = max((int(c.split("-")[1]) for c in codes if re.fullmatch(rf"{prefix}-\d+", c)), default=0)
    return f"{prefix}-{n + 1:03d}"


def proposals_this_week(db: Session, monday: date) -> int:
    return db.scalar(select(func.count()).select_from(StyleRule)
                     .where(StyleRule.proposed_week == monday.isoformat())) or 0


def propose(
    db: Session,
    actor: User,
    *,
    kind: str,
    text: str,
    evidence_ids: list[str],
    topic: str = "",
    example_before: str = "",
    example_after: str = "",
    scope: str = LAU_DAI,
    scope_detail: str = "",
    standard_change: str = "",
    conflict_note: str = "",
    replaces_codes: list[str] | None = None,
    today: date | None = None,
) -> StyleRule:
    """Write one proposal (status DE_XUAT). Raises RuleError when a code-held condition fails."""
    if actor.role != UserRole.LEARNING_AGENT.value:
        _deny(db, actor, "RULE_PROPOSE_DENIED", "", f"role {actor.role} may not propose rules")
        raise RuleError("Chỉ Agent Học hỏi được đề xuất quy tắc.")
    if kind not in KIND_PREFIX:
        raise RuleError("Loại quy tắc phải là diễn đạt hoặc dựng.")
    text = " ".join(str(text).split())
    if not text or len(text) > MAX_TEXT:
        raise RuleError(f"Câu quy tắc phải có chữ và không dài quá {MAX_TEXT} ký tự.")
    if scope not in (LAU_DAI, RIENG_LOAI) or (scope == RIENG_LOAI and not scope_detail.strip()):
        raise RuleError("Phạm vi phải là lâu dài, hoặc riêng một loại có ghi tên loại.")

    replaced: list[StyleRule] = []
    for code in replaces_codes or []:
        rule = db.scalar(select(StyleRule).where(StyleRule.code == code))
        if rule is None or rule.status != DA_XAC_NHAN or rule.kind != kind:
            raise RuleError(f"Không gộp được: {code} không phải quy tắc {KIND_NAME[kind]} đang có hiệu lực.")
        replaced.append(rule)
    ids = list(dict.fromkeys([*map(str, evidence_ids), *(i for r in replaced for i in json.loads(r.evidence_ids))]))

    points = db.scalars(select(FeedbackPoint).where(FeedbackPoint.id.in_(ids))).all() if ids else []
    if len(points) != len(ids):
        raise RuleError("Có căn cứ không tồn tại trong kho ý sửa.")
    if any(p.one_off for p in points):
        raise RuleError("Căn cứ có yêu cầu riêng cho một bài; yêu cầu riêng không thành quy tắc.")
    if any(p.kind != kind for p in points):
        raise RuleError("Căn cứ lẫn ý sửa của loại quy tắc khác.")
    if len(points) < MIN_POINTS or len({p.content_key for p in points}) < MIN_CONTENTS:
        raise RuleError(f"Cần ít nhất {MIN_POINTS} lần sửa từ {MIN_CONTENTS} kịch bản hoặc video khác nhau.")

    monday = week_monday(today or today_vn())
    if proposals_this_week(db, monday) >= MAX_PER_WEEK:
        raise RuleError(f"Tuần này đã đủ {MAX_PER_WEEK} đề xuất.")
    live = db.scalars(select(StyleRule).where(StyleRule.status.in_([DE_XUAT, DA_XAC_NHAN]))).all()
    if any(_plain(r.text) == _plain(text) for r in live):
        raise RuleError("Đã có quy tắc cùng nội dung.")

    rule = StyleRule(
        code=_next_code(db, kind), kind=kind, topic=topic[:32], text=text,
        example_before=example_before[:1500], example_after=example_after[:1500],
        evidence_ids=json.dumps(ids), scope=scope, scope_detail=scope_detail.strip()[:128],
        standard_change=standard_change[:500] if kind == DUNG else "", conflict_note=conflict_note[:500],
        replaces_codes=json.dumps([r.code for r in replaced]), status=DE_XUAT,
        proposed_week=monday.isoformat(), created_by_id=actor.id,
    )
    db.add(rule)
    db.flush()
    db.add(StyleRuleEvent(rule_id=rule.id, action=DE_XUAT, from_status=None, to_status=DE_XUAT, new_text=text,
                          channel="agent", actor_id=actor.id, actor_role=actor.role))
    db.commit()
    return rule


def _set(rule: StyleRule, **fields) -> None:
    rule.__dict__[lm.PERMIT_ATTR] = lm._PERMIT  # noqa: SLF001 — the one place allowed to change a rule
    for key, value in fields.items():
        setattr(rule, key, value)


def decide(
    db: Session,
    actor: User,
    rule_id: str,
    action: str,
    *,
    text: str | None = None,
    note: str = "",
    channel: str = "web",
) -> StyleRule:
    """The Director's decision on one rule. The only way a rule changes."""
    if actor.role != UserRole.HUMAN_DIRECTOR.value or not actor.is_active:
        _deny(db, actor, "RULE_DECISION_DENIED", rule_id, f"role {actor.role} may not decide on rules")
        raise RuleError("Chỉ Director được xác nhận, từ chối hoặc ngừng quy tắc.")
    if action not in ACTIONS:
        raise RuleError("Không rõ quyết định.")
    rule = db.get(StyleRule, rule_id)
    if rule is None:
        raise RuleError("Không có quy tắc này.")
    need, to = ACTIONS[action]
    if rule.status != need:
        raise RuleError(f"Quy tắc {rule.code} đã được quyết định rồi.")
    old_text, new_text = rule.text, rule.text
    if action == SUA_VA_XAC_NHAN:
        new_text = " ".join(str(text or "").split())
        if not new_text or len(new_text) > MAX_TEXT:
            raise RuleError(f"Câu quy tắc mới phải có chữ và không dài quá {MAX_TEXT} ký tự.")
    now = datetime.now(timezone.utc)
    _set(rule, status=to, text=new_text, decided_by_id=actor.id, decided_at=now)
    db.add(StyleRuleEvent(rule_id=rule.id, action=action, from_status=need, to_status=to, old_text=old_text,
                          new_text=new_text, note=note[:1000], channel=channel, actor_id=actor.id,
                          actor_role=actor.role))
    if to == DA_XAC_NHAN:
        for code in json.loads(rule.replaces_codes):
            old = db.scalar(select(StyleRule).where(StyleRule.code == code))
            if old is not None and old.status == DA_XAC_NHAN:
                _set(old, status=NGUNG_AP_DUNG, decided_by_id=actor.id, decided_at=now)
                db.add(StyleRuleEvent(rule_id=old.id, action=NGUNG, from_status=DA_XAC_NHAN, to_status=NGUNG_AP_DUNG,
                                      old_text=old.text, new_text=old.text, note=f"Gộp vào {rule.code}",
                                      channel=channel, actor_id=actor.id, actor_role=actor.role))
    db.commit()
    try:
        sync_documents(db)
    except RuleError as exc:  # the decision stands; the next run writes the documents again
        logger.error("Could not write the confirmed rules: %s", exc)
    return rule


# ---- reading -----------------------------------------------------------------------------------

def active_rules(db: Session, kind: str | None = None) -> list[StyleRule]:
    query = select(StyleRule).where(StyleRule.status == DA_XAC_NHAN).order_by(StyleRule.code)
    if kind:
        query = query.where(StyleRule.kind == kind)
    return list(db.scalars(query))


def rule_out(db: Session, rule: StyleRule) -> dict:
    events = db.scalars(select(StyleRuleEvent).where(StyleRuleEvent.rule_id == rule.id)
                        .order_by(StyleRuleEvent.created_at)).all()
    ids = json.loads(rule.evidence_ids)
    points = db.scalars(select(FeedbackPoint).where(FeedbackPoint.id.in_(ids))).all() if ids else []
    return {
        "id": rule.id, "code": rule.code, "kind": rule.kind, "topic": rule.topic, "text": rule.text,
        "example_before": rule.example_before, "example_after": rule.example_after,
        "scope": rule.scope, "scope_detail": rule.scope_detail, "standard_change": rule.standard_change,
        "conflict_note": rule.conflict_note, "replaces_codes": json.loads(rule.replaces_codes),
        "status": rule.status, "proposed_week": rule.proposed_week,
        "decided_at": rule.decided_at.isoformat() if rule.decided_at else None,
        "evidence": [point_out(p) for p in sorted(points, key=lambda p: p.source_at)],
        "events": [{"action": e.action, "to_status": e.to_status, "channel": e.channel, "note": e.note,
                    "old_text": e.old_text, "new_text": e.new_text, "at": e.created_at.isoformat()} for e in events],
    }


def point_out(p: FeedbackPoint) -> dict:
    return {"id": p.id, "source_id": p.source_id, "source_kind": p.source_kind, "content_key": p.content_key,
            "kind": p.kind, "topic": p.topic, "summary": p.summary, "before": p.before_text,
            "after": p.after_text, "note": p.director_note, "one_off": p.one_off, "at": p.source_at}


# ---- documents ---------------------------------------------------------------------------------

def _vi_day(value: datetime | None) -> str:
    return value.astimezone(VN).strftime("%d/%m/%Y") if value else ""


def render_section(rules: list[StyleRule]) -> str:
    if not rules:
        return "*(Chưa có quy tắc nào.)*"
    blocks = []
    for r in rules:
        scope = "mọi video" if r.scope == LAU_DAI else f"riêng {r.scope_detail}"
        lines = [f"**{r.code}** — {r.text}", f"- Phạm vi: {scope}. Director xác nhận ngày {_vi_day(r.decided_at)}."]
        if r.example_before or r.example_after:
            lines.append(f"- Trước: “{r.example_before}”")
            lines.append(f"- Sau: “{r.example_after}”")
        if r.standard_change:
            lines.append(f"- Đổi con số trong tiêu chuẩn (cần bản tiêu chuẩn mới): {r.standard_change}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def write_section(path: Path, body: str) -> bool:
    """Replace what is between the two markers. Returns True when the file changed."""
    try:
        with path.open(encoding="utf-8", newline="") as f:  # keep the file's own line endings
            text = f.read()
    except OSError as exc:
        raise RuleError(f"Không đọc được {path.name}") from exc
    start, end = text.find(MARK_START), text.find(MARK_END)
    if start < 0 or end < 0 or text.count(MARK_START) != 1 or text.count(MARK_END) != 1 or end < start:
        raise RuleError(f"{path.name} không có đúng hai dấu mốc quy tắc tự động.")
    eol = "\r\n" if "\r\n" in text else "\n"
    head_end = text.index("\n", start) + 1
    new = text[:head_end] + body.rstrip("\n").replace("\n", eol) + eol + text[end:]
    if new == text:
        return False
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(new)
    return True


def sync_documents(db: Session) -> dict[str, bool]:
    """Copy confirmed rules into the handbook (writing) and the editing standard (editing)."""
    return {
        "so_tay": write_section(Path(settings.content_handbook_path), render_section(active_rules(db, DIEN_DAT))),
        "tieu_chuan": write_section(Path(settings.editing_standard_path), render_section(active_rules(db, DUNG))),
    }
