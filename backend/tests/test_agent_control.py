"""Agent control screen (ADR-0016): who may steer agents, and what is actually run."""
import pytest
from sqlalchemy import select

from app.db.models import Agent, AuditLog
from app.services import agent_control


class FakeScheduler:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.fail = False

    def query(self, task_names):
        if self.fail:
            raise agent_control.SchedulerUnavailable("down")
        return {
            n: {"name": n, "state": "Ready", "next": "2026-12-14T00:30:00Z", "last": "2026-12-13T00:30:00Z", "result": 0}
            for n in task_names
        }

    def run(self, task_name):
        if self.fail:
            raise agent_control.SchedulerUnavailable("down")
        self.calls.append(("run", task_name))

    def set_enabled(self, task_name, enabled):
        if self.fail:
            raise agent_control.SchedulerUnavailable("down")
        self.calls.append(("enable" if enabled else "disable", task_name))


@pytest.fixture()
def ctl(client_and_actors, monkeypatch: pytest.MonkeyPatch, tmp_path):
    client, actors = client_and_actors
    fake = FakeScheduler()
    monkeypatch.setattr(agent_control, "scheduler", fake)
    monkeypatch.setattr(agent_control, "LOG_DIR", tmp_path)
    (tmp_path / "market-collect.log").write_text("dong 1\ndong 2\n", encoding="utf-8")
    with actors["session_factory"]() as db:
        for code, name in (
            ("market_data_agent", "Agent A"),
            ("learning_agent", "Agent E"),
            ("content_editor", "Agent B"),
            ("video_editor", "Agent C"),
        ):
            db.add(Agent(code=code, name=name))
        db.commit()
    return client, actors, fake


def _audit(actors, action):
    with actors["session_factory"]() as db:
        return db.scalars(select(AuditLog).where(AuditLog.action == action)).all()


def test_director_sees_every_agent_with_how_it_runs(ctl):
    client, actors, _ = ctl
    res = client.get("/api/agents/control", headers=actors["director_hdr"])
    assert res.status_code == 200
    by_code = {a["code"]: a for a in res.json()}
    assert by_code["market_data_agent"]["mode"] == "windows"
    assert [s["key"] for s in by_code["market_data_agent"]["schedules"]] == ["collect_morning", "collect_evening", "bulletin"]
    assert "dong 2" in by_code["market_data_agent"]["log_tail"]
    assert by_code["content_editor"]["mode"] == "claude_app"
    assert by_code["content_editor"]["schedules"] == []
    assert by_code["video_editor"]["view"] == "produce"


def test_system_admin_may_view(ctl):
    client, actors, _ = ctl
    assert client.get("/api/agents/control", headers=actors["admin_hdr"]).status_code == 200


def test_agent_accounts_are_refused_and_audited(ctl):
    client, actors, fake = ctl
    hdr = actors["agent_hdr"]
    assert client.get("/api/agents/control", headers=hdr).status_code == 403
    assert client.post("/api/agents/market_data_agent/schedules/collect_morning/run", headers=hdr).status_code == 403
    assert client.post("/api/agents/market_data_agent/pause", headers=hdr).status_code == 403
    assert fake.calls == []
    assert len(_audit(actors, "RBAC_DENIED")) == 3


def test_login_required(ctl):
    client, _, _ = ctl
    assert client.get("/api/agents/control").status_code == 401


def test_run_now_runs_only_the_fixed_task_and_audits(ctl):
    client, actors, fake = ctl
    res = client.post("/api/agents/market_data_agent/schedules/bulletin/run", headers=actors["director_hdr"])
    assert res.status_code == 200
    assert fake.calls == [("run", "Agent A - ban tin tuan")]
    [entry] = _audit(actors, "AGENT_RUN_NOW")
    assert entry.resource_id == "market_data_agent" and entry.detail == "schedule=bulletin"


@pytest.mark.parametrize(
    "path, code",
    [
        ("/api/agents/market_data_agent/schedules/..%5C..%5Cevil/run", 404),
        ("/api/agents/market_data_agent/schedules/weekly/run", 404),  # another agent's key
        ("/api/agents/content_editor/schedules/x/run", 400),  # Claude app schedules: not steered here
        ("/api/agents/video_editor/pause", 400),
        ("/api/agents/khong_co/pause", 404),
    ],
)
def test_nothing_outside_the_fixed_list_is_run(ctl, path, code):
    client, actors, fake = ctl
    assert client.post(path, headers=actors["director_hdr"]).status_code == code
    assert fake.calls == []


def test_pause_turns_off_every_schedule_and_blocks_run_now(ctl):
    client, actors, fake = ctl
    hdr = actors["director_hdr"]
    res = client.post("/api/agents/market_data_agent/pause", headers=hdr)
    assert res.status_code == 200 and res.json()["is_active"] is False
    assert fake.calls == [
        ("disable", "Agent A - thu thap sang"),
        ("disable", "Agent A - thu thap chieu"),
        ("disable", "Agent A - ban tin tuan"),
    ]
    assert client.post("/api/agents/market_data_agent/schedules/collect_morning/run", headers=hdr).status_code == 409
    assert len(_audit(actors, "AGENT_PAUSED")) == 1

    fake.calls.clear()
    res = client.post("/api/agents/market_data_agent/resume", headers=hdr)
    assert res.status_code == 200 and res.json()["is_active"] is True
    assert [c[0] for c in fake.calls] == ["enable"] * 3
    assert len(_audit(actors, "AGENT_RESUMED")) == 1


def test_scheduler_down_keeps_the_page_and_changes_nothing(ctl):
    client, actors, fake = ctl
    fake.fail = True
    hdr = actors["director_hdr"]
    res = client.get("/api/agents/control", headers=hdr)
    assert res.status_code == 200
    a = next(x for x in res.json() if x["code"] == "market_data_agent")
    assert a["scheduler_reachable"] is False and a["schedules"][0]["found"] is False
    assert client.post("/api/agents/market_data_agent/pause", headers=hdr).status_code == 503
    with actors["session_factory"]() as db:
        assert db.scalar(select(Agent).where(Agent.code == "market_data_agent")).is_active is True
    assert _audit(actors, "AGENT_PAUSED") == []


def test_no_control_action_touches_approval_status():
    """ADR-0016: steering agents is operations, never approval."""
    import inspect

    from app.api.routes import agents

    source = inspect.getsource(agents)
    assert "approval_status" not in source
    assert "approval_engine" not in source
