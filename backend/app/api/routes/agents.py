import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.db.models import Agent, AgentRun, User, UserRole
from app.db.session import get_db
from app.services import agent_control
from app.services.audit_service import record_audit_log

logger = logging.getLogger(__name__)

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


# ---------- Agent control screen (ADR-0016) ----------

control_roles = require_roles(UserRole.HUMAN_DIRECTOR, UserRole.SYSTEM_ADMIN)


class ScheduleOut(BaseModel):
    key: str
    label: str
    found: bool
    state: str | None
    next_run: str | None
    last_run: str | None
    last_result: int | None


class AgentControlOut(BaseModel):
    code: str
    name: str
    role_description: str
    is_active: bool
    mode: str
    note: str
    view: str | None
    scheduler_reachable: bool
    out_of_sync: bool = False
    schedules: list[ScheduleOut]
    recent_runs: list[AgentRunOut]
    log_tail: str


def _control_view(db: Session, agent: Agent, known: dict | None = None, queried: bool = False) -> AgentControlOut:
    spec = agent_control.spec_for(agent.code)
    schedules, reachable = agent_control.schedule_status(spec, known, queried=queried)
    runs = db.scalars(
        select(AgentRun).where(AgentRun.agent_code == agent.code).order_by(AgentRun.started_at.desc()).limit(5)
    ).all()
    return AgentControlOut(
        code=agent.code,
        name=agent.name,
        role_description=agent.role_description,
        is_active=agent.is_active,
        mode=spec.mode,
        note=spec.note,
        view=spec.view,
        scheduler_reachable=reachable,
        out_of_sync=agent_control.out_of_sync(agent.is_active, schedules, reachable),
        schedules=[ScheduleOut(**s) for s in schedules],
        recent_runs=[AgentRunOut.model_validate(r) for r in runs],
        log_tail=agent_control.log_tail(spec),
    )


def _agent_or_404(db: Session, code: str) -> Agent:
    agent = db.scalar(select(Agent).where(Agent.code == code))
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return agent


def _windows_spec(code: str) -> agent_control.AgentSpec:
    spec = agent_control.spec_for(code)
    if spec.mode != "windows":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This agent is not run by a server schedule",
        )
    return spec


def _scheduler_error(exc: Exception) -> HTTPException:
    logger.warning("Task Scheduler call failed: %s", exc)  # the detail stays on the server
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Task Scheduler unavailable",
    )


@router.get("/control", response_model=list[AgentControlOut])
def agent_control_overview(
    _: User = Depends(control_roles),
    db: Session = Depends(get_db),
) -> list[AgentControlOut]:
    """Every agent with how it runs, its schedules, recent runs and log tail."""
    agents = db.scalars(select(Agent).order_by(Agent.code)).all()
    known = agent_control.query_all()  # one Task Scheduler call for the whole page
    return [_control_view(db, a, known, queried=True) for a in agents]


@router.post("/{code}/schedules/{key}/run", response_model=AgentControlOut)
def run_schedule_now(
    code: str,
    key: str,
    user: User = Depends(control_roles),
    db: Session = Depends(get_db),
) -> AgentControlOut:
    """Start one of the agent's fixed Windows schedules now."""
    agent = _agent_or_404(db, code)
    spec = _windows_spec(code)
    schedule = next((s for s in spec.schedules if s.key == key), None)
    if schedule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")
    if not agent.is_active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Agent is paused")
    run_id = f"{code}:{schedule.key}"
    try:
        info = agent_control.scheduler.query([schedule.task_name]).get(schedule.task_name)
    except (agent_control.SchedulerUnavailable, ValueError) as exc:
        raise _scheduler_error(exc) from exc
    if info and info.get("state") == "Running":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This schedule is already running")
    wait = agent_control.cooldown_left(run_id)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Started a moment ago; try again in {wait}s",
            headers={"Retry-After": str(wait)},
        )
    try:
        agent_control.scheduler.run(schedule.task_name)
    except agent_control.SchedulerUnavailable as exc:
        raise _scheduler_error(exc) from exc
    agent_control.mark_run(run_id)
    record_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="AGENT_RUN_NOW",
        resource_type="agent",
        resource_id=agent.code,
        detail=f"schedule={schedule.key}",
    )
    db.commit()
    return _control_view(db, agent)


def _set_active(db: Session, user: User, code: str, active: bool) -> AgentControlOut:
    agent = _agent_or_404(db, code)
    spec = _windows_spec(code)
    changed: list[agent_control.Schedule] = []
    try:
        for s in spec.schedules:
            agent_control.scheduler.set_enabled(s.task_name, active)
            changed.append(s)
    except agent_control.SchedulerUnavailable as exc:
        stuck = []  # schedules already switched that we could not switch back
        for s in changed:
            try:
                agent_control.scheduler.set_enabled(s.task_name, not active)
            except agent_control.SchedulerUnavailable:
                stuck.append(s.key)
        if stuck:
            record_audit_log(
                db,
                actor_id=user.id,
                actor_role=user.role,
                action="AGENT_SCHEDULE_PARTIAL",
                resource_type="agent",
                resource_id=agent.code,
                detail=f"wanted={'on' if active else 'off'};not_restored={','.join(stuck)}",
            )
            db.commit()
        raise _scheduler_error(exc) from exc
    agent.is_active = active
    record_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action="AGENT_RESUMED" if active else "AGENT_PAUSED",
        resource_type="agent",
        resource_id=agent.code,
        detail=",".join(s.key for s in spec.schedules),
    )
    db.commit()
    db.refresh(agent)
    return _control_view(db, agent)


@router.post("/{code}/pause", response_model=AgentControlOut)
def pause_agent(
    code: str,
    user: User = Depends(control_roles),
    db: Session = Depends(get_db),
) -> AgentControlOut:
    """Turn off every Windows schedule of the agent and mark it paused."""
    return _set_active(db, user, code, False)


@router.post("/{code}/resume", response_model=AgentControlOut)
def resume_agent(
    code: str,
    user: User = Depends(control_roles),
    db: Session = Depends(get_db),
) -> AgentControlOut:
    """Turn the agent's Windows schedules back on."""
    return _set_active(db, user, code, True)
