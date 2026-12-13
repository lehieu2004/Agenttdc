"""Agent E on the Dashboard: page "Học hỏi" (ADR-0014).

Reading is open to any logged-in account. Deciding on a rule is Director only (require_roles, and
rules.decide() checks again). Proposing is Agent E only. Notes on other channels: Director or Agent E.
"""
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.models import User, UserRole
from app.db.session import get_db
from app.learning import notes, rules, service, sources
from app.learning.models import ChannelNote, StyleRule
from app.learning.rules import RuleError

router = APIRouter(prefix="/api/learning", tags=["learning"])


class DecisionIn(BaseModel):
    action: Literal["XAC_NHAN", "SUA_VA_XAC_NHAN", "TU_CHOI", "NGUNG"]
    text: str | None = None
    note: str = ""


class ProposalIn(BaseModel):
    kind: str
    text: str
    evidence_ids: list[str]
    topic: str = ""
    example_before: str = ""
    example_after: str = ""
    scope: str = "LAU_DAI"
    scope_detail: str = ""
    standard_change: str = ""


class NoteIn(BaseModel):
    aspect: str
    observation: str
    channel: str = ""
    link: str = ""


@router.get("/overview")
def overview(_: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    all_rules = db.scalars(select(StyleRule).order_by(StyleRule.code)).all()
    since = (rules.today_vn() - timedelta(days=60)).isoformat()
    pairs = sorted([*sources.script_pairs(db, "2026-12-01"), *sources.video_pairs(db, "2026-12-01")],
                   key=lambda p: p["at"], reverse=True)
    return {
        "report": service.latest_report(db),
        "rules": [rules.rule_out(db, r) for r in all_rules],
        "pairs": pairs[:60],
        "notes": [notes.note_out(n) for n in db.scalars(select(ChannelNote).order_by(ChannelNote.created_at.desc()).limit(50))],
        "performance": service.metrics.summary(db, since),
        "limits": {"per_week": rules.MAX_PER_WEEK, "full_at": rules.FULL_AT},
    }


@router.post("/rules/{rule_id}/decide")
def decide(
    rule_id: str,
    payload: DecisionIn,
    director: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR)),
    db: Session = Depends(get_db),
) -> dict:
    try:
        rule = rules.decide(db, director, rule_id, payload.action, text=payload.text, note=payload.note, channel="web")
    except RuleError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return rules.rule_out(db, rule)


@router.post("/rules")
def propose(
    payload: ProposalIn,
    agent: User = Depends(require_roles(UserRole.LEARNING_AGENT)),
    db: Session = Depends(get_db),
) -> dict:
    try:
        rule = rules.propose(db, agent, **payload.model_dump())
    except RuleError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return rules.rule_out(db, rule)


@router.post("/notes")
def add_note(
    payload: NoteIn,
    actor: User = Depends(require_roles(UserRole.HUMAN_DIRECTOR, UserRole.LEARNING_AGENT)),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return notes.note_out(notes.add_note(db, actor, **payload.model_dump()))
    except notes.NoteError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
