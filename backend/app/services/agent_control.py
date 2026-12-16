"""Agent control screen (ADR-0016): see and steer every agent from the Dashboard.

Agents run three ways: Windows Task Scheduler (folder \\TDC\\), the Claude app's own schedules
(Agent B), or on demand from another Dashboard page (Agents C, D). Only the first can be steered here.

The schedules and log files are fixed in this module. A request only ever picks one of these keys;
no task name, path or command sent by a browser is ever run.
"""
from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

TASK_FOLDER = "\\TDC\\"
LOG_DIR = Path(__file__).resolve().parents[2] / "logs"
LOG_LINES = 30

# Windows Task Scheduler result codes worth naming.
RESULT_RUNNING = 267009  # SCHED_S_TASK_RUNNING
RESULT_NEVER_RUN = 267011  # SCHED_S_TASK_HAS_NOT_RUN

# "Run now" is refused for this long after the last start, so a double click cannot start two runs.
RUN_COOLDOWN_SECONDS = 30
_last_run: dict[str, float] = {}


def cooldown_left(run_id: str) -> int:
    """Seconds still to wait before this schedule may be started again from the screen (0 = may start)."""
    started = _last_run.get(run_id)
    if started is None:
        return 0
    return max(0, int(RUN_COOLDOWN_SECONDS - (time.monotonic() - started) + 0.999))


def mark_run(run_id: str) -> None:
    _last_run[run_id] = time.monotonic()


def is_paused(db, code: str) -> bool:
    """True when the Director paused this agent. Every scheduled entry point checks this, not only the screen."""
    from sqlalchemy import select

    from app.db.models import Agent

    active = db.scalar(select(Agent.is_active).where(Agent.code == code))
    return active is False  # no row yet = never paused


def out_of_sync(is_active: bool, rows: list[dict], reachable: bool) -> bool:
    """The saved on/off flag disagrees with what Task Scheduler really has."""
    states = [r["state"] for r in rows if r["found"]]
    if not reachable or not states:
        return False
    if is_active:
        return any(st == "Disabled" for st in states)
    return any(st != "Disabled" for st in states)


@dataclass(frozen=True)
class Schedule:
    key: str
    task_name: str  # inside TASK_FOLDER
    label: str


@dataclass(frozen=True)
class AgentSpec:
    mode: str  # "windows" | "claude_app" | "on_demand"
    note: str
    schedules: tuple[Schedule, ...] = field(default_factory=tuple)
    logs: tuple[str, ...] = field(default_factory=tuple)
    view: str | None = None  # Dashboard page where work is given to this agent


AGENTS: dict[str, AgentSpec] = {
    "market_data_agent": AgentSpec(
        mode="windows",
        note="Chạy theo lịch Windows trên máy chủ.",
        schedules=(
            Schedule("collect_morning", "Agent A - thu thap sang", "Thu thập buổi sáng"),
            Schedule("collect_evening", "Agent A - thu thap chieu", "Thu thập buổi chiều"),
            Schedule("bulletin", "Agent A - ban tin tuan", "Bản tin tuần (thứ Sáu)"),
        ),
        logs=("market-collect.log", "market-bulletin.log"),
    ),
    "learning_agent": AgentSpec(
        mode="windows",
        note="Chạy theo lịch Windows trên máy chủ.",
        schedules=(Schedule("weekly", "Agent E - hoc hoi tuan", "Học hỏi tuần (Chủ nhật)"),),
        logs=("learning-week.log",),
    ),
    "content_editor": AgentSpec(
        mode="claude_app",
        note="Chạy bằng 4 lịch trong ứng dụng Claude; bật, tắt các lịch đó trong ứng dụng Claude.",
    ),
    "video_editor": AgentSpec(
        mode="on_demand",
        note="Chạy khi được giao: chọn cảnh quay và bấm dựng ở trang Sản xuất.",
        view="produce",
    ),
    "ai_controller_qc": AgentSpec(
        mode="on_demand",
        note="Tự chạy khi Agent C dựng xong; kiểm lại ở trang Phê duyệt.",
        view="review",
    ),
}

DEFAULT_SPEC = AgentSpec(mode="on_demand", note="Chạy khi được giao việc.")


def spec_for(code: str) -> AgentSpec:
    return AGENTS.get(code, DEFAULT_SPEC)


class SchedulerUnavailable(RuntimeError):
    """Windows Task Scheduler could not be reached or refused the change."""


class WindowsScheduler:
    """Thin wrapper over Task Scheduler. Every name comes from AGENTS, never from a request."""

    timeout = 20

    def query(self, task_names: list[str]) -> dict[str, dict]:
        if not task_names:
            return {}
        names = ",".join(f"'{n}'" for n in task_names)
        script = (
            "$r=@(); foreach($n in @(" + names + ")){"
            f"$t=Get-ScheduledTask -TaskPath '{TASK_FOLDER}' -TaskName $n -ErrorAction SilentlyContinue;"
            "if($t){$i=$t|Get-ScheduledTaskInfo;"
            "$r+=[pscustomobject]@{name=$n;state=\"$($t.State)\";"
            "next=$(if($i.NextRunTime){$i.NextRunTime.ToUniversalTime().ToString('o')});"
            "last=$(if($i.LastRunTime){$i.LastRunTime.ToUniversalTime().ToString('o')});"
            "result=$i.LastTaskResult}}};"
            "ConvertTo-Json -InputObject $r -Compress"
        )
        out = self._call(["powershell", "-NoProfile", "-NonInteractive", "-Command", script])
        rows = json.loads(out or "[]")
        if isinstance(rows, dict):
            rows = [rows]
        return {row["name"]: row for row in rows}

    def run(self, task_name: str) -> None:
        self._call(["schtasks", "/run", "/tn", TASK_FOLDER + task_name])

    def set_enabled(self, task_name: str, enabled: bool) -> None:
        self._call(["schtasks", "/change", "/tn", TASK_FOLDER + task_name, "/enable" if enabled else "/disable"])

    def _call(self, args: list[str]) -> str:
        try:
            done = subprocess.run(args, capture_output=True, timeout=self.timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise SchedulerUnavailable(str(exc)) from exc
        if done.returncode != 0:
            raise SchedulerUnavailable(done.stderr.decode("utf-8", "replace").strip() or f"exit {done.returncode}")
        return done.stdout.decode("utf-8", "replace").strip()


scheduler = WindowsScheduler()  # tests replace this


def query_all() -> dict[str, dict] | None:
    """One Task Scheduler call for every known schedule (the overview); None when unreachable."""
    names = [s.task_name for spec in AGENTS.values() for s in spec.schedules]
    try:
        return scheduler.query(names)
    except (SchedulerUnavailable, ValueError):
        return None


def schedule_status(spec: AgentSpec, known: dict[str, dict] | None = None, *, queried: bool = False) -> tuple[list[dict], bool]:
    """Each schedule of an agent with its Task Scheduler state; False when the scheduler was unreachable.

    Pass queried=True with the result of query_all() to avoid asking Task Scheduler again.
    """
    if not spec.schedules:
        return [], True
    if queried:
        found, reachable = known or {}, known is not None
    else:
        try:
            found, reachable = scheduler.query([s.task_name for s in spec.schedules]), True
        except (SchedulerUnavailable, ValueError):
            found, reachable = {}, False
    rows = []
    for s in spec.schedules:
        info = found.get(s.task_name)
        result = info.get("result") if info else None
        rows.append(
            {
                "key": s.key,
                "label": s.label,
                "found": info is not None,
                "state": info.get("state") if info else None,
                "next_run": info.get("next") if info else None,
                "last_run": None if result == RESULT_NEVER_RUN or not info else info.get("last"),
                "last_result": result,
            }
        )
    return rows, reachable


def log_tail(spec: AgentSpec, lines: int = LOG_LINES) -> str:
    """The last lines of the agent's log files (read only, newest file content last)."""
    parts = []
    for name in spec.logs:
        path = LOG_DIR / name
        if not path.is_file():
            continue
        with path.open("rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 16_000))
            text = fh.read().decode("utf-8", "replace")
        tail = text.splitlines()[-lines:]
        parts.append(f"── {name} ──\n" + "\n".join(tail))
    return "\n\n".join(parts)
