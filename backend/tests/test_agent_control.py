"""Agent control screen (ADR-0016): who may steer agents, and what is actually run."""
import pytest
from sqlalchemy import select

from app.db.models import Agent, AuditLog
from app.services import agent_control


class FakeScheduler:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.fail = False
        self.fail_on: str | None = None  # only this task fails to change
        self.state = "Ready"

    def query(self, task_names):
        if self.fail:
            raise agent_control.SchedulerUnavailable("down")
        return {
            n: {"name": n, "state": self.state, "next": "2026-12-14T00:30:00Z", "last": "2026-12-13T00:30:00Z", "result": 0}
            for n in task_names
        }

    def run(self, task_name):
        if self.fail:
            raise agent_control.SchedulerUnavailable("down")
        self.calls.append(("run", task_name))

    def set_enabled(self, task_name, enabled):
        if self.fail or task_name == self.fail_on:
            raise agent_control.SchedulerUnavailable("down")
        self.calls.append(("enable" if enabled else "disable", task_name))


@pytest.fixture()
def ctl(client_and_actors, monkeypatch: pytest.MonkeyPatch, tmp_path):
    client, actors = client_and_actors
    fake = FakeScheduler()
    agent_control._last_run.clear()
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


def test_run_now_refused_while_the_schedule_is_running(ctl):
    client, actors, fake = ctl
    fake.state = "Running"
    res = client.post("/api/agents/market_data_agent/schedules/collect_morning/run", headers=actors["director_hdr"])
    assert res.status_code == 409
    assert fake.calls == []


def test_run_now_twice_in_a_row_starts_only_once(ctl):
    client, actors, fake = ctl
    url = "/api/agents/market_data_agent/schedules/collect_morning/run"
    assert client.post(url, headers=actors["director_hdr"]).status_code == 200
    res = client.post(url, headers=actors["director_hdr"])
    assert res.status_code == 429 and int(res.headers["Retry-After"]) > 0
    assert fake.calls == [("run", "Agent A - thu thap sang")]
    # another schedule of the same agent is not blocked
    assert client.post("/api/agents/market_data_agent/schedules/bulletin/run", headers=actors["director_hdr"]).status_code == 200


def test_failed_pause_in_the_middle_puts_back_what_it_changed(ctl):
    client, actors, fake = ctl
    fake.fail_on = "Agent A - thu thap chieu"  # the 2nd of 3
    res = client.post("/api/agents/market_data_agent/pause", headers=actors["director_hdr"])
    assert res.status_code == 503
    assert fake.calls == [("disable", "Agent A - thu thap sang"), ("enable", "Agent A - thu thap sang")]
    with actors["session_factory"]() as db:
        assert db.scalar(select(Agent).where(Agent.code == "market_data_agent")).is_active is True
    assert _audit(actors, "AGENT_SCHEDULE_PARTIAL") == []


def test_failed_pause_that_cannot_be_undone_is_audited(ctl):
    client, actors, fake = ctl

    class Flaky(FakeScheduler):
        def set_enabled(self, task_name, enabled):
            if task_name == "Agent A - thu thap chieu" or (enabled and task_name == "Agent A - thu thap sang"):
                raise agent_control.SchedulerUnavailable("down")
            self.calls.append(("enable" if enabled else "disable", task_name))

    agent_control.scheduler = Flaky()  # the ctl fixture restores the module attribute afterwards
    res = client.post("/api/agents/market_data_agent/pause", headers=actors["director_hdr"])
    assert res.status_code == 503
    [entry] = _audit(actors, "AGENT_SCHEDULE_PARTIAL")
    assert "not_restored=collect_morning" in entry.detail


def test_503_does_not_leak_scheduler_details(ctl):
    client, actors, fake = ctl
    fake.fail = True
    res = client.post("/api/agents/market_data_agent/pause", headers=actors["director_hdr"])
    assert res.status_code == 503 and "down" not in res.text


def test_overview_flags_a_switch_that_disagrees_with_task_scheduler(ctl):
    client, actors, fake = ctl
    fake.state = "Disabled"  # Windows says off while the database says on
    res = client.get("/api/agents/control", headers=actors["director_hdr"])
    by_code = {a["code"]: a for a in res.json()}
    assert by_code["market_data_agent"]["out_of_sync"] is True
    assert by_code["content_editor"]["out_of_sync"] is False  # no Windows schedule to compare
    fake.state = "Ready"
    res = client.get("/api/agents/control", headers=actors["director_hdr"])
    assert all(a["out_of_sync"] is False for a in res.json())


@pytest.mark.parametrize("command, code", [("market-collect", "market_data_agent"), ("market-bulletin", "market_data_agent"), ("learning-run", "learning_agent")])
def test_a_paused_agent_does_not_run_from_the_command_line(ctl, monkeypatch, command, code):
    from types import SimpleNamespace

    from app import cli

    client, actors, _ = ctl
    assert client.post(f"/api/agents/{code}/pause", headers=actors["director_hdr"]).status_code == 200
    monkeypatch.setattr(cli, "SessionLocal", actors["session_factory"])
    monkeypatch.setattr(cli, "Base", SimpleNamespace(metadata=SimpleNamespace(create_all=lambda **_: None)))
    monkeypatch.setattr("sys.argv", ["app.cli", command])
    monkeypatch.setattr(cli, "_market_command", lambda *a: pytest.fail("ran while paused"))
    monkeypatch.setattr(cli, "_learning_command", lambda *a: pytest.fail("ran while paused"))
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert "tạm dừng" in str(stop.value)


def test_every_schedule_name_is_plain_text():
    """The PowerShell query is built from these names, so they must never hold a quote or a symbol."""
    import re

    for spec in agent_control.AGENTS.values():
        for schedule in spec.schedules:
            assert re.fullmatch(r"[A-Za-z0-9 \-]+", schedule.task_name), schedule.task_name
