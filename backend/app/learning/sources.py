"""Agent E: read the raw feedback that Agents B, C and D already keep (ADR-0014). Reads only.

A "pair" is one thing the Director did that can be learned from, with what was there before and
after. Script pairs come from Agent B's history (script_versions, script_reviews, content_inputs);
video pairs come from approval_history joined with Agent C's video_edit_runs and Agent D's qc_reports.
"""
import difflib
import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ApprovalHistory, ApprovalRequest, ApprovalStatus, QcReport, VideoEditRun
from app.learning.models import DIEN_DAT, DUNG, FeedbackPoint
from app.services import script_history


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", (text or "").lower())


def edit_size(before: str, after: str) -> float:
    """Share of words changed between two texts, 0–100."""
    a, b = _words(before), _words(after)
    if not a and not b:
        return 0.0
    same = sum(block.size for block in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks())
    return round(100 * (1 - 2 * same / (len(a) + len(b))), 1)


def _script_text(side: dict | None) -> str:
    if not side:
        return ""
    if "drafts" in side:
        return "\n\n".join(d["text"] for d in side["drafts"])
    return side.get("text", "")


def script_pairs(db: Session, since: str) -> list[dict[str, Any]]:
    """Agent B's before/after pairs, each with a stable source_id. Incomplete pairs are kept, flagged."""
    out = []
    for p in script_history.history(db, since):
        before, after = p.get("before"), p.get("after")
        b_ref = ",".join(d["id"] for d in before["drafts"]) if before and "drafts" in before else (before or {}).get("sha256", "")
        a_ref = (after or {}).get("sha256", "")
        b_text, a_text = _script_text(before), _script_text(after)
        out.append({
            "source_id": f"{p['kind']}:{p['date']}:{b_ref[:40]}:{a_ref[:16]}"[:128],
            "source_kind": p["kind"],
            "kind": DIEN_DAT,
            "content_key": f"kich-ban:{p['date']}",
            "at": p["at"],
            "note": p.get("note", ""),
            "title": (after or before or {}).get("title", "") if isinstance(after or before, dict) else "",
            "before": b_text,
            "after": a_text,
            "complete": bool(b_text and a_text),
            "edit_size": edit_size(b_text, a_text) if b_text and a_text else None,
        })
    return out


def _run_out(run: VideoEditRun | None) -> dict:
    if run is None:
        return {}
    return {"run_id": run.id, "standard_version": run.standard_version, "metrics": json.loads(run.metrics),
            "overrides": json.loads(run.overrides), "warnings": json.loads(run.warnings),
            "revision_note": run.revision_note}


def video_pairs(db: Session, since: str) -> list[dict[str, Any]]:
    """Each decision of the Director on a video made by Agent C, with its measurements and Agent D's report."""
    rows = db.execute(
        select(ApprovalHistory, ApprovalRequest)
        .join(ApprovalRequest, ApprovalRequest.id == ApprovalHistory.approval_request_id)
        .where(ApprovalHistory.to_status.in_([ApprovalStatus.APPROVED.value, ApprovalStatus.REVISION_REQUIRED.value]))
        .order_by(ApprovalHistory.created_at)
    ).all()
    out = []
    for hist, req in rows:
        if hist.created_at.date().isoformat() < since:
            continue
        run = db.scalar(select(VideoEditRun).where(VideoEditRun.asset_version_id == req.asset_version_id))
        if run is None:
            continue  # not a video of Agent C
        earlier = db.scalars(select(VideoEditRun).where(VideoEditRun.task_id == run.task_id,
                                                        VideoEditRun.created_at < run.created_at)).all()
        later = db.scalar(select(VideoEditRun).where(VideoEditRun.task_id == run.task_id,
                                                     VideoEditRun.created_at > run.created_at)
                          .order_by(VideoEditRun.created_at).limit(1))
        qc = db.scalar(select(QcReport).where(QcReport.asset_version_id == req.asset_version_id)
                       .order_by(QcReport.created_at.desc()).limit(1))
        approved = hist.to_status == ApprovalStatus.APPROVED.value
        out.append({
            "source_id": f"VIDEO:{hist.id}",
            "source_kind": ("VIDEO_DUYET_NGAY" if not earlier else "VIDEO_DUYET") if approved else "VIDEO_CAN_SUA",
            "kind": DUNG,
            "content_key": f"video:{run.task_id}",
            "at": hist.created_at.isoformat(timespec="seconds"),
            "note": hist.note,
            "title": run.script_date,
            "script_date": run.script_date,
            "before": _run_out(run),
            "after": _run_out(later) if not approved else {},
            "qc": {"verdict": qc.verdict, "outcome": qc.outcome,
                   "items": [i for i in json.loads(qc.items) if i.get("ket_qua") != "DAT"]} if qc else None,
            "approved": approved,
            "first_time": approved and not earlier,
            "complete": approved or later is not None or bool(hist.note.strip()),
        })
    return out


def new_pairs(db: Session, since: str) -> list[dict[str, Any]]:
    """Complete pairs not yet split into edit ideas (approved-at-once videos teach by comparison only)."""
    done = set(db.scalars(select(FeedbackPoint.source_id)).all())
    pairs = [*script_pairs(db, since), *video_pairs(db, since)]
    return [p for p in pairs if p["complete"] and p["source_id"] not in done and p["source_kind"] != "VIDEO_DUYET_NGAY"
            and not (p["kind"] == DUNG and p.get("approved"))]
