"""Agent D: check one video version before the Director sees it (ADR-0013).

Rules held by code, not by prompts:
- Agent D acts as the qc_agent account (role QC_AGENT). Its only status change is DRAFT → IN_REVIEW,
  and the Approval Engine refuses it unless a passing report for exactly the sealed file exists.
- A report is a new row in qc_reports; rows are never changed or deleted.
- Nothing here edits the video, the script or the phrase lists, and nothing here approves.
"""
import hashlib
import json
import logging
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    AgentRun,
    ApprovalRequest,
    ApprovalStatus,
    AssetVersion,
    QcReport,
    Task,
    User,
    UserRole,
    VideoEditRun,
)
from app.qc import checks, rules
from app.services import script_service
from app.services.audit_service import record_audit_log
from app.services.storage_service import read_media_artifact
from app.video import align, render
from app.video import standard as std
from app.video.speech import Recognizer

logger = logging.getLogger(__name__)

AGENT_CODE = "ai_controller_qc"
QC_USERNAME = "qc_agent"
CHECKER = "qc_agent v1"

ClaudeReader = Callable[[str], list[dict]]  # transcript → flags; raises when it cannot read


class QcError(Exception):
    """The check cannot go on; the message is for the Director, in Vietnamese."""


def qc_user(db: Session) -> User:
    user = db.scalar(select(User).where(User.username == QC_USERNAME))
    if user is None:
        user = User(username=QC_USERNAME, display_name="Agent Kiểm duyệt", role=UserRole.QC_AGENT.value)
        db.add(user)
        db.commit()
    if user.role != UserRole.QC_AGENT.value:
        raise QcError("Tài khoản qc_agent không có đúng vai trò Agent Kiểm duyệt.")
    return user


def latest_report(db: Session, asset_version_id: str) -> QcReport | None:
    return db.scalar(select(QcReport).where(QcReport.asset_version_id == asset_version_id)
                     .order_by(QcReport.created_at.desc()).limit(1))


def report_out(r: QcReport | None) -> dict | None:
    if r is None:
        return None
    items = json.loads(r.items)
    order = {checks.CHUA_DAT: 0, checks.CAN_NGUOI_XEM: 1, checks.DAT: 2}
    items.sort(key=lambda i: (order.get(i["ket_qua"], 3), 0 if i.get("muc") == checks.CHAN else 1, i["ma"]))
    count = {k: sum(1 for i in items if i["ket_qua"] == k) for k in order}
    return {"id": r.id, "version_id": r.version_id, "asset_version_id": r.asset_version_id, "verdict": r.verdict,
            "outcome": r.outcome, "note": r.note, "created_at": r.created_at.isoformat(),
            "file_sha256": r.file_sha256, "script_date": r.script_date, "standard_version": r.standard_version,
            "rules_version": r.rules_version[:12], "checker": r.checker, "counts": count, "items": items,
            "measurements": json.loads(r.measurements)}


# ---- reading the facts store -------------------------------------------------------------------

def _facts(db: Session, short_ids: list[str]) -> dict[str, dict]:
    """Every cited fact as it is NOW, whatever its status (a fact can fall out after approval)."""
    if not short_ids:
        return {}
    try:
        from app.market.models import MarketFact, MarketSource
        from app.market.query import citation
    except ImportError:  # pragma: no cover
        return {}
    out = {}
    for sid in set(short_ids):
        row = db.execute(select(MarketFact, MarketSource).join(MarketSource, MarketSource.code == MarketFact.source_code)
                         .where(MarketFact.id.like(f"{sid}%")).order_by(MarketFact.created_at.desc()).limit(1)).first()
        if row is None:
            continue
        f, s = row
        out[sid] = {"value": f.value, "unit": f.unit, "period": f.period, "status": f.status,
                    "terms": s.terms_status, "published_at": f.published_at, "citation": citation(f, s)}
    return out


# ---- Claude reading for "lấp lửng" sentences (T5) ----------------------------------------------

CLAUDE_PROMPT = """Bạn là người kiểm duyệt nội dung cho một kênh video ngắn của TDC về cà phê và nguyên liệu \
công nghiệp, dành cho lãnh đạo doanh nghiệp. Hàng hóa phái sinh chỉ được nói như công cụ quản trị rủi ro giá.

Đọc lời trong video dưới đây. Liệt kê những câu nghe như:
- khuyên người xem mua hoặc bán, vào lệnh, đầu cơ;
- hứa hẹn lợi nhuận hoặc nói như không có rủi ro;
- dự báo giá như một điều chắc chắn (không có chữ "có thể", "nếu", "theo ... dự báo").
Không liệt kê câu chỉ nêu dữ kiện có nguồn, câu giải thích cách doanh nghiệp phòng ngừa rủi ro, hay câu \
nhận định có rào đón rõ ràng. Không chắc thì vẫn liệt kê, vì người duyệt sẽ đọc lại. Không có câu nào thì trả danh \
sách rỗng. Chép đúng câu gốc, lý do viết tiếng Việt, ngắn.

LỜI TRONG VIDEO:
"""

CLAUDE_SCHEMA = {
    "type": "object",
    "properties": {"cau_can_xem": {"type": "array", "items": {
        "type": "object", "properties": {"cau": {"type": "string"}, "ly_do": {"type": "string"}},
        "required": ["cau", "ly_do"], "additionalProperties": False}}},
    "required": ["cau_can_xem"],
    "additionalProperties": False,
}


def claude_reader(transcript: str) -> list[dict]:
    """One Messages API call. Same raw-HTTP style as the rest of the backend (no SDK installed)."""
    if not settings.anthropic_api_key:
        raise QcError("chưa có khóa Claude")
    resp = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01",
                 "anthropic-beta": "server-side-fallback-2026-07-01", "content-type": "application/json"},
        json={"model": settings.qc_model, "max_tokens": 8000, "fallbacks": "default",
              "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": CLAUDE_SCHEMA}},
              "messages": [{"role": "user", "content": CLAUDE_PROMPT + transcript}]},
        timeout=180,
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("stop_reason") == "refusal":
        raise QcError("Claude từ chối đọc")
    if data.get("stop_reason") == "max_tokens":
        raise QcError("câu trả lời của Claude bị cắt")
    text = next((b["text"] for b in data.get("content", []) if b.get("type") == "text"), "")
    flags = json.loads(text)["cau_can_xem"]
    return [{"cau": str(f["cau"])[:300], "ly_do": str(f["ly_do"])[:200]} for f in flags]


# ---- the check ---------------------------------------------------------------------------------

def _script_still_approved(db: Session, day: str, sha: str) -> tuple[bool, str, dict | None]:
    item = script_service.find_item(script_service.load_plan(day[:7]), day) if day else None
    if item is None or not item.get("script", {}).get("lines"):
        return False, f"Không còn kịch bản ngày {day}.", None
    now_sha = script_service.script_hash(item)
    review = script_service.latest_review(db, day, now_sha)
    if now_sha != sha:
        return False, "Kịch bản đã bị sửa sau khi dựng; video không còn đúng bản đã duyệt.", item
    if review is None or review.status != script_service.APPROVED:
        return False, "Lần quyết định mới nhất về kịch bản này không phải Duyệt.", item
    return True, f"Mã băm kịch bản ngày {day} khớp lần Director duyệt mới nhất.", item


def _hear(video: Path, work: Path, recognizer: Recognizer | None) -> list[align.HeardWord] | None:
    try:
        if recognizer is None:
            from app.video.speech import recognize as recognizer  # noqa: PLC0415 — loads the model only when used
        wav = work / "speech.wav"
        render.extract_speech_audio(video, wav)
        return recognizer(wav, 0)
    except Exception as exc:  # noqa: BLE001 — not hearing is reported as "needs a human", never as a pass
        logger.warning("QC speech recognition failed: %s", exc)
        return None


def _black_start(video: Path) -> float:
    proc = render.ffmpeg("-t", "3", "-i", str(video), "-vf", "blackdetect=d=0.1:pix_th=0.10", "-an", "-f", "null", "-")
    m = re.search(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)", proc.stderr)
    return float(m.group(2)) if m and float(m.group(1)) <= 0.05 else 0.0


def run_checks(db: Session, *, asset: AssetVersion, run: VideoEditRun, data: bytes, work: Path,
               recognizer: Recognizer | None, reader: ClaudeReader | None, today: datetime) -> tuple[list, dict]:
    video = work / "video.mp4"
    video.write_bytes(data)
    edit = json.loads(run.edit_list or "{}")
    metrics = json.loads(run.metrics or "{}")
    cues, overlays = edit.get("cues", []), edit.get("overlays", [])
    r = rules.load()

    info = render.probe_output(video)
    loudness = render.measure_loudness(video)
    duration = info["duration_sec"]
    silences = render.inner_silences(video, duration)
    long_mutes = render.inner_silences(video, duration, checks.LONG_MUTE_SEC)
    black = _black_start(video)
    items = checks.technical(info, loudness, silences, long_mutes, black, cues, overlays, metrics)

    ok, why, item = _script_still_approved(db, run.script_date, run.script_sha256)
    heard = _hear(video, work, recognizer)
    if item is None:
        items.append(checks.item("S1", "Kịch bản còn đúng bản đã duyệt", checks.CHUA_DAT, why, checks.CHAN))
    else:
        items += checks.script_match((ok, why), item, cues, overlays, heard, r.disclaimer)
        items += checks.figures(item, _facts(db, [str(s["fact_id"])[:8] for s in item.get("sources") or []
                                                 if isinstance(s, dict) and s.get("fact_id")]), today)

    said = [(None, ln.get("say", "")) for ln in (item or {}).get("script", {}).get("lines", [])]
    places = {
        "lời thoại kịch bản": said,
        "phụ đề": [(c["start"], c["text"]) for c in cues],
        "chữ trên hình": [(o["start"], o["text"]) for o in overlays if o.get("kind") != "LEGAL"],
    }
    transcript = ""
    if heard:
        # Windows of 12 words, overlapping, so a phrase across a boundary is still found and timed.
        places["lời nói thật"] = [(heard[k].start, " ".join(w.text for w in heard[k:k + 12]))
                                  for k in range(0, len(heard), 6)]
        transcript = " ".join(w.text for w in heard)
    to_read = "\n".join(t for _, t in said) + ("\n\n(Lời máy nghe được trong video:)\n" + transcript if transcript else "")
    claude_flags, claude_note = None, ""
    try:
        claude_flags = (reader or claude_reader)(to_read)
    except Exception as exc:  # noqa: BLE001 — a failed read leaves the item for the Director
        claude_note = str(exc) if isinstance(exc, QcError) else "lỗi khi gọi Claude"
        logger.warning("QC Claude read failed: %s", exc)
    items += checks.compliance(r, places, overlays, duration, claude_flags, claude_note)

    recorded = json.loads(run.source_files or "{}")
    from app.video.service import hash_sources, source_folder  # noqa: PLC0415 — avoid an import cycle
    folder = source_folder(run.folder_no)
    items += checks.footage(recorded, hash_sources(folder) if folder.is_dir() else None,
                            edit.get("voice_chain", ""))
    measurements = {**info, **loudness, "inner_silences": silences, "long_mutes": long_mutes, "black_start": black,
                    "speech_heard_words": len(heard) if heard is not None else None,
                    "claude_model": settings.qc_model if claude_flags is not None else None}
    return items, measurements


def check_version(
    db: Session,
    asset_version_id: str,
    *,
    recognizer: Recognizer | None = None,
    reader: ClaudeReader | None = None,
    today: datetime | None = None,
    notify: bool = True,
) -> QcReport:
    """Check a DRAFT video version; submit it to the Director if nothing blocks, else return it."""
    actor = qc_user(db)
    asset = db.get(AssetVersion, asset_version_id)
    if asset is None:
        raise QcError("Không có phiên bản video này.")
    req = db.scalar(select(ApprovalRequest).where(ApprovalRequest.asset_version_id == asset.id))
    run = db.scalar(select(VideoEditRun).where(VideoEditRun.asset_version_id == asset.id))
    if req is None or run is None:
        raise QcError("Agent D chỉ kiểm video do Agent Dựng video tạo.")
    if req.approval_status != ApprovalStatus.DRAFT.value:
        raise QcError(f"Video đang ở trạng thái {req.approval_status}; chỉ kiểm bản nháp chưa gửi duyệt.")
    task = db.get(Task, asset.task_id)
    agent_run = AgentRun(agent_code=AGENT_CODE, task_id=asset.task_id, status="RUNNING", model_used=CHECKER)
    db.add(agent_run)
    db.commit()
    base = dict(asset_version_id=asset.id, version_id=asset.version_id, task_id=asset.task_id,
                video_edit_run_id=run.id, script_date=run.script_date, script_sha256=run.script_sha256,
                standard_version=run.standard_version, rules_version=rules.load().version, checker=CHECKER,
                created_by_id=actor.id)
    work = Path(settings.video_work_dir) / f"qc-{uuid.uuid4().hex[:8]}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        data = read_media_artifact(asset.artifact_uri)
        sha = hashlib.sha256(data).hexdigest()
        items, measurements = run_checks(db, asset=asset, run=run, data=data, work=work, recognizer=recognizer,
                                         reader=reader, today=today or checks.now_utc())
        items.append(checks.file_seal(sha))
        verdict = checks.verdict(items)
        blocked = verdict == checks.CHUA_DAT
        report = QcReport(**base, file_sha256=sha, items=json.dumps(items, ensure_ascii=False, default=str),
                          measurements=json.dumps(measurements, ensure_ascii=False, default=str), verdict=verdict,
                          outcome="RETURNED" if blocked else "SUBMITTED")
        db.add(report)
        if blocked:
            record_audit_log(db, actor_id=actor.id, actor_role=actor.role, action="QC_RETURNED",
                             resource_type="asset_version", resource_id=asset.version_id,
                             detail=", ".join(i["ma"] for i in items if i["muc"] == checks.CHAN
                                              and i["ket_qua"] == checks.CHUA_DAT))
            db.commit()
        else:
            from app.services.approval_engine import submit_for_review  # noqa: PLC0415
            db.flush()
            submit_for_review(db, request_id=req.id, actor=actor,
                              note=f"Agent D đã kiểm: {_counts_text(items)}")
        summary = f"{asset.version_id}: {_verdict_text(verdict)} — {_counts_text(items)}"
        agent_run.status, agent_run.output_summary, agent_run.finished_at = "SUCCEEDED", summary, checks.now_utc()
        db.commit()
        db.refresh(report)
    except Exception as exc:  # noqa: BLE001 — every failure leaves an ERROR report and the video as a draft
        db.rollback()
        message = exc.detail if hasattr(exc, "detail") else str(exc)
        report = QcReport(**base, verdict=checks.CHUA_DAT, outcome="ERROR", note=f"Máy kiểm lỗi: {message}"[:2000])
        db.add(report)
        agent_run.status, agent_run.output_summary, agent_run.finished_at = "FAILED", str(message)[:500], checks.now_utc()
        db.commit()
        db.refresh(report)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if notify:
        _notify(task.title if task else asset.version_id, report)
    return report


def override(db: Session, asset_version_id: str, director: User, reason: str) -> QcReport:
    """The Director sends a returned video to approval anyway. Kept as a new report row."""
    if director.role != UserRole.HUMAN_DIRECTOR.value:
        record_audit_log(db, actor_id=director.id, actor_role=director.role, action="UNAUTHORIZED_QC_OVERRIDE",
                         resource_type="asset_version", resource_id=asset_version_id, detail="")
        db.commit()
        raise QcError("Chỉ Director được gửi duyệt video Agent D đã trả lại.")
    if not reason.strip():
        raise QcError("Ghi lý do vẫn gửi duyệt.")
    last = latest_report(db, asset_version_id)
    req = db.scalar(select(ApprovalRequest).where(ApprovalRequest.asset_version_id == asset_version_id))
    if last is None or req is None or req.approval_status != ApprovalStatus.DRAFT.value:
        raise QcError("Video này không ở trạng thái bị trả lại.")
    from app.services.approval_engine import submit_for_review  # noqa: PLC0415
    fields = {k: getattr(last, k) for k in ("asset_version_id", "version_id", "task_id", "video_edit_run_id",
                                            "file_sha256", "script_date", "script_sha256", "standard_version",
                                            "rules_version", "items", "measurements", "verdict", "checker")}
    report = QcReport(**fields, outcome="DIRECTOR_OVERRIDE", note=reason.strip()[:2000], created_by_id=director.id)
    db.add(report)
    db.flush()
    submit_for_review(db, request_id=req.id, actor=director, note=f"Director vẫn gửi duyệt: {reason.strip()}")
    db.refresh(report)
    return report


def _counts_text(items: list[dict]) -> str:
    c = {k: sum(1 for i in items if i["ket_qua"] == k) for k in (checks.DAT, checks.CAN_NGUOI_XEM, checks.CHUA_DAT)}
    return f"{c[checks.DAT]} Đạt, {c[checks.CAN_NGUOI_XEM]} Cần người xem, {c[checks.CHUA_DAT]} Chưa đạt"


def _verdict_text(v: str) -> str:
    return {checks.DAT: "Đạt", checks.CAN_NGUOI_XEM: "Cần người xem", checks.CHUA_DAT: "Chưa đạt"}[v]


def _notify(title: str, report: QcReport) -> None:
    from app.services import telegram_service  # noqa: PLC0415

    if not telegram_service.is_configured():
        return
    items = json.loads(report.items or "[]")
    if report.outcome == "SUBMITTED":
        text = (f"🔔 Video chờ duyệt\n\n{title}\nPhiên bản: {report.version_id}\n"
                f"Phiếu kiểm tra: {_verdict_text(report.verdict)} — {_counts_text(items)}\n\n"
                f"Mở trên máy tính để xem video và phiếu: {settings.dashboard_url}")
    elif report.outcome == "RETURNED":
        blocks = [f"• {i['ten']}: {i['chi_tiet']}" for i in items
                  if i["ket_qua"] == checks.CHUA_DAT and i["muc"] == checks.CHAN]
        text = (f"⛔ Agent Kiểm duyệt trả lại video\n\n{title}\nPhiên bản: {report.version_id}\n\n"
                + "\n".join(blocks[:8]) + f"\n\nXem phiếu, dựng lại, hoặc bấm \"Vẫn gửi duyệt\": {settings.dashboard_url}")
    else:
        text = (f"⚠️ Agent Kiểm duyệt không kiểm được video\n\n{title}\nPhiên bản: {report.version_id}\n"
                f"{report.note}\n\nAnh/chị vẫn xem và gửi duyệt được trên Bảng điều khiển: {settings.dashboard_url}")
    try:
        telegram_service.send_message(text)
    except Exception as exc:  # noqa: BLE001 — a message never breaks the check
        logger.warning("QC notification failed: %s", exc)


def reports_for_dashboard(db: Session, limit: int = 50) -> list[dict]:
    rows = db.scalars(select(QcReport).order_by(QcReport.created_at.desc()).limit(limit)).all()
    return [report_out(r) for r in rows]

