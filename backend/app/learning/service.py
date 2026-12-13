"""Agent E: the weekly run, Sunday 21:00 (ADR-0014), and the weekly report.

Order: split new before/after pairs into edit ideas → group repeated ideas into at most 5 proposals
(code refuses any without enough evidence) → read video numbers → study sample videos → write the
confirmed rules into the documents → build, keep and send the report.

Nothing here confirms a rule, edits a script or a video, or posts anything outside.
"""
import json
import logging
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import AgentRun, ScriptReview, ScriptVersion, User, UserRole
from app.learning import ai, metrics, notes, rules, sources
from app.learning.models import (
    DA_XAC_NHAN,
    DE_XUAT,
    DIEN_DAT,
    DUNG,
    TU_CHOI,
    ChannelNote,
    FeedbackPoint,
    LearningReport,
    StyleRule,
)
from app.services.script_service import APPROVED, REVISION_REQUIRED
from app.services.telegram_service import TelegramError, is_configured, send_message

logger = logging.getLogger(__name__)

AGENT_CODE = "learning_agent"
USERNAME = "learning_agent"
EXTRACTOR_NAME = "claude:" + settings.learning_model
NO_POINT = "KHONG_CO_Y"
LOOKBACK_DAYS = 120
BASELINE_WEEK = "2026-12-14"  # first week Agent B runs for real (ADR-0011)


def learning_user(db: Session) -> User:
    user = db.scalar(select(User).where(User.username == USERNAME))
    if user is None:
        user = User(username=USERNAME, display_name="Agent Học hỏi", role=UserRole.LEARNING_AGENT.value)
        db.add(user)
        db.commit()
    if user.role != UserRole.LEARNING_AGENT.value:
        raise rules.RuleError("Tài khoản learning_agent không có đúng vai trò Agent Học hỏi.")
    return user


def _week_bounds(monday: date) -> tuple[datetime, datetime]:
    start = datetime.combine(monday, time(0), rules.VN).astimezone(timezone.utc)
    return start, start + timedelta(days=7)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# ---- step 1: edit ideas ------------------------------------------------------------------------

def extract_new(db: Session, extractor: ai.Extractor, since: str) -> dict[str, Any]:
    saved = pairs = 0
    errors = []
    for pair in sources.new_pairs(db, since):
        pairs += 1
        try:
            found = extractor(pair)
        except ai.AiError as exc:
            errors.append(f"Chưa tách được {pair['source_kind']} {pair['content_key']}: {exc}")
            continue
        common = {"source_id": pair["source_id"], "source_kind": pair["source_kind"],
                  "content_key": pair["content_key"], "kind": pair["kind"], "director_note": pair.get("note", "")[:2000],
                  "source_at": pair.get("at", ""), "extracted_by": EXTRACTOR_NAME}
        kept = 0
        for p in found:
            topic = str(p.get("chu_de", "KHAC"))
            summary = str(p.get("tom_tat", "")).strip()
            if not summary:
                continue
            db.add(FeedbackPoint(**common, topic=topic if topic in ai.TOPICS[pair["kind"]] else "KHAC",
                                 before_text=str(p.get("truoc", ""))[:1000], after_text=str(p.get("sau", ""))[:1000],
                                 summary=summary[:500], one_off=bool(p.get("rieng_bai_nay"))))
            kept += 1
        if kept == 0:  # remember the pair, so it is not read again every week
            db.add(FeedbackPoint(**common, topic=NO_POINT, summary="Không tách được ý sửa nào.", one_off=True))
        db.commit()
        saved += kept
    return {"pairs": pairs, "points": saved, "errors": errors}


# ---- step 2: proposals -------------------------------------------------------------------------

def _usable_points(db: Session) -> list[FeedbackPoint]:
    taken = set()
    for r in db.scalars(select(StyleRule).where(StyleRule.status.in_([DE_XUAT, DA_XAC_NHAN]))):
        taken.update(json.loads(r.evidence_ids))
    return [p for p in db.scalars(select(FeedbackPoint).order_by(FeedbackPoint.source_at))
            if not p.one_off and p.topic != NO_POINT and p.id not in taken]


def _worth_asking(points: list[FeedbackPoint], cleanup: bool, db: Session) -> bool:
    if cleanup and len(rules.active_rules(db)) >= 2:
        return True
    for kind in (DIEN_DAT, DUNG):
        if len({p.content_key for p in points if p.kind == kind}) >= rules.MIN_CONTENTS:
            return True
    return False


def propose_new(db: Session, grouper: ai.Grouper, today: date) -> dict[str, Any]:
    user = learning_user(db)
    monday = rules.week_monday(today)
    slots = rules.MAX_PER_WEEK - rules.proposals_this_week(db, monday)
    cleanup = today.day <= 7  # first Sunday of the month
    points = _usable_points(db)
    result: dict[str, Any] = {"proposed": [], "refused": [], "errors": [], "cleanup": cleanup}
    if slots <= 0 or not _worth_asking(points, cleanup, db):
        return result
    by_id = {p.id: p for p in points}
    context = {
        "slots": slots, "cleanup": cleanup,
        "y_sua": [{"ma": p.id, "loai": p.kind, "chu_de": p.topic, "bai": p.content_key, "tom_tat": p.summary,
                   "truoc": p.before_text, "sau": p.after_text, "ghi_chu": p.director_note[:300]} for p in points],
        "dang_co": [{"ma": r.code, "loai": r.kind, "quy_tac": r.text} for r in rules.active_rules(db)],
        "da_tu_choi": [{"ma": r.code, "loai": r.kind, "quy_tac": r.text}
                       for r in db.scalars(select(StyleRule).where(StyleRule.status == TU_CHOI))],
    }
    try:
        candidates = grouper(context)
    except ai.AiError as exc:
        result["errors"].append(f"Chưa gom được ý sửa: {exc}")
        return result
    candidates.sort(key=lambda c: -len(c.get("can_cu") or []))
    for c in candidates:
        if len(result["proposed"]) >= slots:
            break
        example = by_id.get(str(c.get("vi_du", ""))) or next(
            (by_id[i] for i in c.get("can_cu") or [] if i in by_id), None)
        conflict = str(c.get("co_the_mau_thuan", "")).strip()
        try:
            rule = rules.propose(
                db, user, kind=str(c.get("loai", "")), text=str(c.get("quy_tac", "")),
                evidence_ids=[str(i) for i in c.get("can_cu") or []], topic=str(c.get("chu_de", "")),
                example_before=example.before_text if example else "", example_after=example.after_text if example else "",
                scope=str(c.get("pham_vi", "LAU_DAI")), scope_detail=str(c.get("ten_loai", "")),
                standard_change=str(c.get("doi_con_so", "")), conflict_note=conflict,
                replaces_codes=[str(x) for x in c.get("gop_cac_quy_tac") or []], today=today)
            result["proposed"].append(rule.id)
        except rules.RuleError as exc:
            result["refused"].append({"quy_tac": str(c.get("quy_tac", ""))[:300], "ly_do": str(exc)})
    return result


# ---- the report --------------------------------------------------------------------------------

def script_stats(db: Session, monday: date) -> dict[str, Any]:
    start, end = _week_bounds(monday)
    reviews = db.scalars(select(ScriptReview).order_by(ScriptReview.created_at)).all()
    week = [r for r in reviews if start <= _aware(r.created_at) < end]
    days = sorted({r.script_date for r in week})
    sheet_days = set(db.scalars(select(ScriptVersion.script_date).where(ScriptVersion.origin == "DIRECTOR_SHEET")).all())
    first = {}
    for r in reviews:
        first.setdefault(r.script_date, r)
    approved_first = [d for d in days if first[d].status == APPROVED and d not in sheet_days]
    revisions = [r for r in week if r.status == REVISION_REQUIRED]
    sizes = [p["edit_size"] for p in sources.script_pairs(db, (monday - timedelta(days=14)).isoformat())
             if p["edit_size"] is not None and start <= _aware(datetime.fromisoformat(p["at"])) < end]
    return {
        "week_start": monday.isoformat(), "scripts_decided": len(days), "approved_first_time": len(approved_first),
        "approved_first_pct": round(100 * len(approved_first) / len(days), 1) if days else None,
        "revision_requests": len(revisions),
        "revisions_per_script": round(len(revisions) / len(days), 2) if days else None,
        "sheet_edits": sum(1 for d in days if d in sheet_days),
        "avg_edit_size_pct": round(sum(sizes) / len(sizes), 1) if sizes else None,
    }


def video_stats(db: Session, monday: date) -> dict[str, Any]:
    start, end = _week_bounds(monday)
    pairs = sources.video_pairs(db, (monday - timedelta(days=60)).isoformat())
    week = [p for p in pairs if start <= _aware(datetime.fromisoformat(p["at"])) < end]
    firsts = [p for p in week if p["approved"] and p["first_time"]]
    decided = {p["content_key"] for p in week}
    groups: dict[str, list[dict]] = {"duyet_ngay": [], "can_sua": []}
    for p in pairs:
        if p["source_kind"] == "VIDEO_DUYET_NGAY":
            groups["duyet_ngay"].append(p["before"].get("metrics", {}))
        elif p["source_kind"] == "VIDEO_CAN_SUA":
            groups["can_sua"].append(p["before"].get("metrics", {}))
    compare = None
    if len(groups["duyet_ngay"]) >= 2 and len(groups["can_sua"]) >= 2:
        compare = {}
        for name, items in groups.items():
            compare[name] = {}
            for k in sorted({k for m in items for k, v in m.items() if isinstance(v, (int, float))}):
                values = [m[k] for m in items if isinstance(m.get(k), (int, float))]
                compare[name][k] = round(sum(values) / len(values), 2) if values else None
    over, missed = [], []
    for p in week:
        if not p["qc"]:
            continue
        if p["approved"] and p["first_time"] and p["qc"]["verdict"] in ("CAN_NGUOI_XEM", "CHUA_DAT"):
            over.append({"video": p["content_key"], "items": [i.get("ma") for i in p["qc"]["items"]]})
        if not p["approved"] and p["qc"]["verdict"] == "DAT":
            missed.append({"video": p["content_key"], "note": p["note"][:300]})
    return {"videos_decided": len(decided), "approved_first_time": len(firsts),
            "compare_metrics": compare, "qc_over_flagged": over, "qc_missed": missed}


def build_report(db: Session, monday: date, run: dict[str, Any] | None = None) -> dict[str, Any]:
    week_rules = db.scalars(select(StyleRule).where(StyleRule.proposed_week == monday.isoformat())
                            .order_by(StyleRule.code)).all()
    pending = db.scalars(select(StyleRule).where(StyleRule.status == DE_XUAT).order_by(StyleRule.code)).all()
    active = rules.active_rules(db)
    all_points = db.scalars(select(FeedbackPoint)).all()
    usable = [p for p in all_points if not p.one_off and p.topic != NO_POINT]
    start, end = _week_bounds(monday)
    week_notes = [n for n in db.scalars(select(ChannelNote).order_by(ChannelNote.created_at))
                  if start <= _aware(n.created_at) < end + timedelta(days=1)]
    counts = {k: sum(1 for r in active if r.kind == k) for k in (DIEN_DAT, DUNG)}
    baseline = date.fromisoformat(BASELINE_WEEK)
    report = {
        "week_start": monday.isoformat(),
        "week_end": (monday + timedelta(days=6)).isoformat(),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scripts": script_stats(db, monday),
        "scripts_last_week": script_stats(db, monday - timedelta(days=7)),
        "scripts_baseline": script_stats(db, baseline) if monday > baseline else None,
        "videos": video_stats(db, monday),
        "points_total": len(usable),
        "points_by_topic": {t: sum(1 for p in usable if p.topic == t) for t in sorted({p.topic for p in usable})},
        "proposed_this_week": [rules.rule_out(db, r) for r in week_rules],
        "pending": [r.code for r in pending],
        "active_counts": counts,
        "store_nearly_full": [rules.KIND_NAME[k] for k, n in counts.items() if n >= rules.FULL_AT],
        "performance": metrics.summary(db, (monday - timedelta(days=28)).isoformat()),
        "channel_notes": [notes.note_out(n) for n in week_notes],
        "run": run or {},
    }
    if not week_rules:
        report["no_proposal_reason"] = ("Tuần này chưa có ý sửa nào lặp lại từ 2 lần ở 2 bài khác nhau, "
                                        "chưa đề xuất quy tắc.")
    return report


# ---- Telegram ----------------------------------------------------------------------------------

def _pct(value) -> str:
    return "–" if value is None else f"{value:g}%"


def report_message(report: dict[str, Any]) -> str:
    s = report["scripts"]
    d1, d2 = date.fromisoformat(report["week_start"]), date.fromisoformat(report["week_end"])
    lines = [f"📚 Báo cáo học hỏi tuần {d1:%d/%m}–{d2:%d/%m}",
             f"Kịch bản đã quyết: {s['scripts_decided']}; duyệt ngay lần đầu: {s['approved_first_time']} "
             f"({_pct(s['approved_first_pct'])}); lần yêu cầu sửa: {s['revision_requests']}; "
             f"mức sửa trung bình: {_pct(s['avg_edit_size_pct'])}.",
             f"Ý sửa đã tích lũy: {report['points_total']}. Quy tắc đang có hiệu lực: "
             f"{report['active_counts'][DIEN_DAT]} diễn đạt, {report['active_counts'][DUNG]} dựng."]
    proposed = report["proposed_this_week"]
    lines.append(f"Quy tắc đề xuất tuần này: {len(proposed)}." if proposed else report.get("no_proposal_reason", ""))
    if report["store_nearly_full"]:
        lines.append(f"⚠️ Kho quy tắc {', '.join(report['store_nearly_full'])} sắp đầy, nên dọn.")
    v = report["videos"]
    if v["videos_decided"]:
        lines.append(f"Video đã quyết: {v['videos_decided']}; duyệt ngay: {v['approved_first_time']}.")
    perf = report["performance"]
    if perf["count"]:
        lines.append(f"Số liệu xem: {perf['count']} video có số.")
    lines.append(f"\nXem đầy đủ trên Bảng điều khiển, trang Học hỏi: {settings.dashboard_url}")
    return "\n".join(x for x in lines if x)


def proposal_message(rule: dict[str, Any]) -> str:
    kind = "Quy tắc diễn đạt" if rule["kind"] == DIEN_DAT else "Quy tắc dựng"
    scope = "mọi video" if rule["scope"] == "LAU_DAI" else f"riêng {rule['scope_detail']}"
    lines = [f"💡 {kind} {rule['code']} (đề xuất)", rule["text"], f"Phạm vi: {scope}. "
             f"Căn cứ: {len(rule['evidence'])} lần sửa ở {len({e['content_key'] for e in rule['evidence']})} bài."]
    if rule["example_before"] or rule["example_after"]:
        lines += [f"Trước: “{rule['example_before']}”", f"Sau: “{rule['example_after']}”"]
    if rule["replaces_codes"]:
        lines.append(f"Gộp và thay: {', '.join(rule['replaces_codes'])}")
    if rule["standard_change"]:
        lines.append(f"Đổi con số trong tiêu chuẩn: {rule['standard_change']}")
    if rule["conflict_note"]:
        lines.append(f"⚠️ Có thể mâu thuẫn: {rule['conflict_note']}")
    lines.append("Muốn sửa câu chữ: làm trên Bảng điều khiển.")
    return "\n".join(lines)


def send_report(report: dict[str, Any]) -> list[str]:
    """Send the report and one message with buttons per new proposal. Returns problems, never raises."""
    if not is_configured():
        return ["Chưa cài Telegram; báo cáo chỉ có trên Bảng điều khiển."]
    problems = []
    try:
        send_message(report_message(report))
        for rule in report["proposed_this_week"]:
            if rule["status"] != DE_XUAT:
                continue
            send_message(proposal_message(rule), buttons=[
                {"text": "✅ Xác nhận", "callback_data": f"rule:ok:{rule['id']}"},
                {"text": "❌ Từ chối", "callback_data": f"rule:no:{rule['id']}"},
            ])
    except TelegramError as exc:
        problems.append(f"Gửi Telegram lỗi: {exc}")
    return problems


def telegram_decide(db: Session, action: str, rule_id: str) -> tuple[bool, str]:
    """A button pressed in the Director's own Telegram chat (the caller checked the chat). Same decide()."""
    directors = db.scalars(select(User).where(User.role == UserRole.HUMAN_DIRECTOR.value, User.is_active.is_(True))).all()
    if len(directors) != 1:
        return False, "⚠️ Chưa lưu được. Hãy quyết định trên Bảng điều khiển."
    try:
        rule = rules.decide(db, directors[0], rule_id, rules.XAC_NHAN if action == "ok" else rules.TU_CHOI_ACTION,
                            channel="telegram")
    except rules.RuleError as exc:
        return False, f"⚠️ {exc}"
    except (SQLAlchemyError, OSError) as exc:
        db.rollback()
        logger.error("Could not save a rule decision: %s", type(exc).__name__)
        return False, "⚠️ Chưa lưu được vì hệ thống đang lỗi. Hãy thử lại sau."
    word = "Đã xác nhận" if rule.status == DA_XAC_NHAN else "Đã từ chối"
    return True, f"{'✅' if rule.status == DA_XAC_NHAN else '❌'} {word} quy tắc {rule.code}."


# ---- the weekly run ----------------------------------------------------------------------------

def run_week(
    db: Session,
    today: date,
    *,
    extractor: ai.Extractor = ai.extract,
    grouper: ai.Grouper = ai.group,
    studier: ai.Studier = ai.study,
    measurer: Callable[[Path], dict] | None = None,
    listener: Callable[[Path], str] | None = None,
    youtube_client=None,
    send: bool = True,
) -> dict[str, Any]:
    started = datetime.now(timezone.utc)
    user = learning_user(db)
    since = (today - timedelta(days=LOOKBACK_DAYS)).isoformat()
    run: dict[str, Any] = {"errors": []}

    run["extract"] = extract_new(db, extractor, since)
    run["errors"] += run["extract"].pop("errors")
    run["proposals"] = propose_new(db, grouper, today)
    run["errors"] += run["proposals"].pop("errors")

    run["tiktok"] = metrics.import_tiktok_folder(db, today)
    try:
        run["youtube"] = metrics.fetch_youtube(db, today, client=youtube_client)
    except metrics.MetricsError as exc:
        run["youtube"] = {"saved": 0, "skipped": 0, "errors": [str(exc)]}
        run["errors"].append(str(exc))

    kwargs = {k: v for k, v in (("measurer", measurer), ("listener", listener)) if v is not None}
    run["samples"] = notes.study_folder(db, user, studier, **kwargs)
    try:
        run["documents"] = rules.sync_documents(db)
    except rules.RuleError as exc:
        run["errors"].append(str(exc))

    monday = rules.week_monday(today)
    report = build_report(db, monday, run)
    problems = send_report(report) if send else []
    report["run"]["errors"] += problems
    db.add(LearningReport(week_start=monday.isoformat(), content=json.dumps(report, ensure_ascii=False)))
    summary = (f"{run['extract']['points']} ý sửa mới, {len(report['proposed_this_week'])} quy tắc đề xuất, "
               f"{len(run['errors'])} lỗi")
    db.add(AgentRun(agent_code=AGENT_CODE, status="FAILED" if run["errors"] and not report["proposed_this_week"]
                    and run["extract"]["pairs"] and not run["extract"]["points"] else "SUCCESS",
                    model_used=settings.learning_model, output_summary=summary, started_at=started,
                    finished_at=datetime.now(timezone.utc)))
    db.commit()
    return report


def latest_report(db: Session) -> dict[str, Any] | None:
    row = db.scalar(select(LearningReport).order_by(LearningReport.created_at.desc()).limit(1))
    return json.loads(row.content) if row else None
