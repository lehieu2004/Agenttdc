"""Agent B, the content editor (ADR-0011): versions kept forever, edit history, runs, checks."""
import json
from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app import notify
from app.core.config import settings
from app.db.models import Agent, AgentRun, AppendOnlyError, ContentInput, ScriptReview, ScriptVersion
from app.services import script_history, script_service, telegram_bot, telegram_service
from app.services.script_service import script_hash

DAY = "2026-12-14"
CHAT = "42"
WORDS_OK = " ".join(["chữ"] * 240)  # 240 words: about 83 seconds


@pytest.fixture()
def ctx(client_and_actors, tmp_path, monkeypatch: pytest.MonkeyPatch):
    client, actors = client_and_actors
    calls: list[tuple[str, dict]] = []
    handbook = tmp_path / "so-tay.md"
    handbook.write_text('# Sổ tay\n\n## Câu cấm\n- "chắc chắn tăng"\n- "nên mua ngay"\n\n## Khác\n- "không phải câu cấm"\n',
                        encoding="utf-8")

    def fake_api(token, method, **params):
        calls.append((method, params))

    monkeypatch.setattr(settings, "content_plan_dir", str(tmp_path))
    monkeypatch.setattr(settings, "content_handbook_path", str(handbook))
    monkeypatch.setattr(settings, "telegram_bot_token", "x")
    monkeypatch.setattr(settings, "telegram_chat_id", CHAT)
    monkeypatch.setattr(telegram_service, "call_api", fake_api)
    monkeypatch.setattr(telegram_bot, "call_api", fake_api)
    monkeypatch.setattr(notify, "open_db", actors["session_factory"])

    class Ctx:
        session_factory = staticmethod(actors["session_factory"])
        path = tmp_path / "2026-12.json"

        def write(self, say: str = WORDS_OK, **extra) -> str:
            plan = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {"items": []}
            old = next((i for i in plan["items"] if i["date"] == DAY), {})
            item = {"date": DAY, "title": "Giá cà phê", **extra,
                    "script": {"lines": [{"say": say, "show": "biểu đồ"}], "duration_sec": round(len(say.split()) / 2.9)}}
            for key in ("notified_at", "notified_sha256"):
                if key in old:
                    item[key] = old[key]
            plan = {"month": "2026-12", "sheet_url": "", "items": [item]}
            self.path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            return script_hash(item)

        def send(self) -> None:
            notify.send_script(force=False, day=DAY)

        def post(self, decision: str, sha: str, note: str = "") -> int:
            body = {"decision": decision, "script_sha256": sha, "note": note}
            return client.post(f"/api/content/{DAY}/review", headers=actors["director_hdr"], json=body).status_code

        def versions(self) -> list[ScriptVersion]:
            with self.session_factory() as db:
                return db.scalars(select(ScriptVersion).order_by(ScriptVersion.created_at)).all()

        def history(self) -> list[dict]:
            with self.session_factory() as db:
                return script_history.history(db, "2026-12-01")

    c = Ctx()
    c.calls = calls
    return c


# ---- Before and after --------------------------------------------------------------------------

def test_a_decision_keeps_the_exact_words_judged(ctx) -> None:
    sha = ctx.write("Lời đầu tiên")
    assert ctx.post("APPROVED", sha) == 204
    [v] = ctx.versions()
    assert (v.script_sha256, v.captured_on, v.origin) == (sha, "REVIEW", "AI")
    assert json.loads(v.content)["script"]["lines"][0]["say"] == "Lời đầu tiên"
    assert v.handbook_sha256 is not None


def test_pressing_twice_keeps_one_copy(ctx) -> None:
    sha = ctx.write()
    ctx.post("APPROVED", sha)
    ctx.post("APPROVED", sha)
    assert len(ctx.versions()) == 1


def test_kept_versions_cannot_be_changed_or_deleted(ctx) -> None:
    ctx.post("APPROVED", ctx.write())
    with ctx.session_factory() as db:
        v = db.scalar(select(ScriptVersion))
        v.title = "khác"
        with pytest.raises(AppendOnlyError):
            db.flush()
        db.rollback()
        db.delete(db.scalar(select(ScriptVersion)))
        with pytest.raises(AppendOnlyError):
            db.flush()


def test_no_decision_without_its_copy(ctx, monkeypatch) -> None:
    def broken(*args, **kwargs):
        raise OperationalError("x", {}, Exception("down"))

    monkeypatch.setattr(script_service, "record_version", broken)
    with pytest.raises(OperationalError):  # the web returns an error; nothing is half-saved
        ctx.post("APPROVED", ctx.write())
    with ctx.session_factory() as db:
        assert db.scalar(select(ScriptReview)) is None


def test_sending_keeps_the_version_sent(ctx) -> None:
    sha = ctx.write()
    ctx.send()
    [v] = ctx.versions()
    assert (v.script_sha256, v.captured_on) == (sha, "SENT")


def test_sending_works_when_the_database_is_down(ctx, monkeypatch, capsys) -> None:
    def down():
        raise OperationalError("x", {}, Exception("down"))

    monkeypatch.setattr(notify, "open_db", down)
    ctx.write()
    ctx.send()
    assert [m for m, _ in ctx.calls] == ["sendMessage"]
    assert "Chưa lưu được" in capsys.readouterr().err


def test_revision_gives_a_before_and_after_pair(ctx) -> None:
    before = ctx.write("Bản cũ")
    ctx.send()
    assert ctx.post("REVISION_REQUIRED", before, note="Mở đầu nêu con số trước") == 204
    after = ctx.write("Bản mới")  # the hourly schedule rewrites and sends again
    ctx.send()
    [pair] = ctx.history()
    assert pair["kind"] == "CAN_SUA" and pair["note"] == "Mở đầu nêu con số trước"
    assert (pair["before"]["sha256"], pair["before"]["text"]) == (before, "Bản cũ")
    assert (pair["after"]["sha256"], pair["after"]["text"]) == (after, "Bản mới")


def test_revision_on_telegram_is_kept_too(ctx) -> None:
    sha = ctx.write("Bản cũ")
    with ctx.session_factory() as db:
        telegram_bot._decide(db, DAY, sha[:16], "REVISION_REQUIRED", "Ngắn hơn")
    [pair] = ctx.history()
    assert pair["channel"] == "telegram" and pair["before"]["text"] == "Bản cũ" and pair["after"] is None


def test_a_draft_and_its_polished_script_are_paired(ctx) -> None:
    with ctx.session_factory() as db:
        draft = ContentInput(week_start=DAY, text="Nháp của tôi", channel="telegram",
                             received_at=datetime(2026, 12, 13, 9, tzinfo=timezone.utc))
        db.add(draft)
        db.commit()
        draft_id = draft.id
    ctx.write("Bản chuốt", draft_input_ids=[draft_id])
    ctx.send()
    [pair] = ctx.history()
    assert pair["kind"] == "CHUOT_BAN_NHAP"
    assert pair["before"]["drafts"][0]["text"] == "Nháp của tôi"
    assert pair["after"]["text"] == "Bản chuốt"


def test_content_inputs_show_their_id(ctx) -> None:
    from datetime import date

    with ctx.session_factory() as db:
        script_service.save_input(db, "ý tưởng", datetime(2026, 12, 12, 20), "telegram")
        [row] = script_service.inputs_for_week(db, date(2026, 12, 14))
    assert row["id"] and row["text"] == "ý tưởng"


# ---- Edits on the Google Sheet -----------------------------------------------------------------

def sheet(ctx, text: str) -> list[dict]:
    with ctx.session_factory() as db:
        return script_history.record_sheet_edits(db, [{"date": DAY, "text": text}])


def test_director_edit_on_the_sheet_is_kept_as_a_pair(ctx) -> None:
    sha = ctx.write("Lời của AI")
    ctx.send()
    assert sheet(ctx, "Lời  của AI\n") == []  # only spaces differ
    [res] = sheet(ctx, "Lời Director tự viết")
    assert res["result"] == "DIRECTOR_DA_SUA"
    sheet(ctx, "Lời Director tự viết")  # the next hourly run sees it again
    assert [v.origin for v in ctx.versions()] == ["AI", "DIRECTOR_SHEET"]
    [pair] = ctx.history()
    assert pair["kind"] == "SUA_TREN_SHEET"
    assert (pair["before"]["sha256"], pair["after"]["text"]) == (sha, "Lời Director tự viết")


def test_sheet_is_ignored_while_the_ai_is_writing(ctx) -> None:
    ctx.write("Lời mới chưa gửi")
    assert sheet(ctx, "Lời trên Sheet")[0]["result"] == "AI_DANG_VIET"
    assert ctx.versions() == []


def test_an_old_ai_version_left_on_the_sheet_is_not_an_edit(ctx) -> None:
    ctx.write("Bản một")
    ctx.send()
    ctx.write("Bản hai")
    ctx.send()
    assert sheet(ctx, "Bản một")[0]["result"] == "SHEET_CU"
    assert all(v.origin == "AI" for v in ctx.versions())


# ---- Ideas -------------------------------------------------------------------------------------

def test_ideas_show_all_seven_parts(ctx) -> None:
    full = {"date": DAY, "pillar": "Tài chính & hàng hóa", "title": "Robusta lên đỉnh", "hook": "Giá tăng gấp đôi",
            "evidence": [{"text": "Robusta 4.500 USD/tấn", "source": "MXV", "date": "2026-12-11", "fact_id": "ab12cd34"},
                         {"text": "Xuất khẩu giảm", "source": "Báo X", "url": "http://x"}],
            "angle": "Chi phí đầu vào", "key_points": ["Ý một", "Ý hai"], "duration_target_sec": 85, "why": "Tuần này"}
    thin = {"date": "2026-12-15", "pillar": "Góc nhìn cá nhân", "title": "Chuyện thật"}
    ctx.path.write_text(json.dumps({"month": "2026-12", "items": [full, thin]}, ensure_ascii=False), encoding="utf-8")
    notify.send_ideas("2026-12-14")
    text = ctx.calls[0][1]["text"]
    for part in ("Giá tăng gấp đôi", "Robusta 4.500 USD/tấn (MXV, 2026-12-11) [F:ab12cd34]", "⚠️ chưa qua kho",
                 "Góc khai thác: Chi phí đầu vào", "- Ý hai", "khoảng 85 giây", "Vì sao tuần này: Tuần này"):
        assert part in text
    second = text.split("2. ")[1]
    assert second.count("(thiếu)") == 6  # everything but the title


def test_old_ideas_are_sent_as_before(ctx) -> None:
    old = {"date": DAY, "pillar": "Kiến thức dễ hiểu", "title": "Cũ", "hook": "Mở", "why": "Vì"}
    ctx.path.write_text(json.dumps({"month": "2026-12", "items": [old]}, ensure_ascii=False), encoding="utf-8")
    notify.send_ideas("2026-12-14")
    text = ctx.calls[0][1]["text"]
    assert "Mở đầu: \"Mở\"" in text and "(thiếu)" not in text


# ---- Dashboard ---------------------------------------------------------------------------------

def test_a_run_shows_on_the_dashboard(ctx, client_and_actors) -> None:
    client, actors = client_and_actors
    with ctx.session_factory() as db:
        script_history.record_run(db, job="tdc-kich-ban-tuan", status="THANH_CONG", summary="7 kịch bản")
        script_history.record_run(db, job="tdc-goi-y-tuan", status="LOI", summary="Docker tắt")
        agent = db.scalar(select(Agent).where(Agent.code == "content_editor"))
        assert agent is not None and agent.can_approve is False
    runs = client.get("/api/agents/runs", headers=actors["director_hdr"]).json()
    assert {(r["agent_code"], r["status"]) for r in runs} == {("content_editor", "SUCCESS"), ("content_editor", "FAILED")}
    assert any(r["output_summary"] == "[tdc-kich-ban-tuan] 7 kịch bản" for r in runs)


def test_runs_only_for_known_schedules_and_statuses(ctx) -> None:
    with ctx.session_factory() as db:
        with pytest.raises(ValueError):
            script_history.record_run(db, job="market-collect", status="THANH_CONG", summary="x")
        with pytest.raises(ValueError):
            script_history.record_run(db, job="tdc-goi-y-tuan", status="APPROVED", summary="x")
        assert db.scalars(select(AgentRun)).all() == []


# ---- Checks before sending ---------------------------------------------------------------------

def check(ctx) -> dict:
    with ctx.session_factory() as db:
        return script_history.check_script(db, DAY)


def test_a_good_script_passes(ctx) -> None:
    ctx.write()
    result = check(ctx)
    assert result["ok"], result["problems"]


def test_length_is_counted(ctx) -> None:
    ctx.write(" ".join(["chữ"] * 150))
    assert any("150 tiếng" in p for p in check(ctx)["problems"])


def test_banned_phrases_come_from_the_handbook(ctx) -> None:
    assert script_history.banned_phrases(settings.content_handbook_path) == ["chắc chắn tăng", "nên mua ngay"]
    ctx.write(WORDS_OK + " giá Chắc chắn tăng")
    assert any("chắc chắn tăng" in p for p in check(ctx)["problems"])


def test_unknown_fact_ids_and_unverified_numbers_are_caught(ctx) -> None:
    ctx.write(sources=[{"fact_id": "deadbeef", "source": "MXV"}, {"source": "Báo X", "chưa qua kho": True}],
              score={"missing": ""})
    problems = check(ctx)["problems"]
    assert any("deadbeef" in p for p in problems)
    assert any("chưa qua kho" in p for p in problems)


def test_story_placeholders_must_be_flagged(ctx) -> None:
    ctx.write(WORDS_OK + " [CHUYỆN CỦA BẠN: lần đầu chốt giá]", score={"missing": ""})
    assert not check(ctx)["ok"]
    ctx.write(WORDS_OK + " [CHUYỆN CỦA BẠN: lần đầu chốt giá]", score={"missing": "Cần chuyện thật"})
    assert check(ctx)["ok"]


def test_a_missing_script_is_reported(ctx) -> None:
    ctx.path.write_text(json.dumps({"month": "2026-12", "items": []}), encoding="utf-8")
    assert check(ctx)["ok"] is False


def test_sheet_dates_may_be_written_the_sheet_way(ctx) -> None:
    assert script_history.sheet_day("14/12/2026") == DAY and script_history.sheet_day("1/2/2027") == "2027-02-01"
    ctx.write("Lời của AI")
    ctx.send()
    with ctx.session_factory() as db:
        [res] = script_history.record_sheet_edits(db, [{"date": "14/12/2026", "text": "Lời mới"}])
    assert res == {"date": DAY, "result": "DIRECTOR_DA_SUA", "text": "Lời mới"}
