from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.models import Agent, AgentRun, User
from app.db.session import get_db

router = APIRouter(prefix="/api/agents", tags=["agents"])


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    code: str
    name: str
    department_id: str | None
    role_description: str
    can_approve: bool
    is_active: bool


class AgentRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    agent_code: str
    task_id: str | None
    status: str
    model_used: str
    output_summary: str
    started_at: datetime
    finished_at: datetime | None


@router.get("", response_model=list[AgentOut])
def list_agents(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Agent]:
    return list(db.scalars(select(Agent).order_by(Agent.code)).all())


@router.get("/runs", response_model=list[AgentRunOut])
def list_agent_runs(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AgentRun]:
    return list(
        db.scalars(select(AgentRun).order_by(AgentRun.started_at.desc()).limit(limit)).all()
    )
