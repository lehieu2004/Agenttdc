import json
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app import notify
from app.core.config import settings
from app.db.models import AuditLog, ScriptReview, User
from app.services import telegram_bot, telegram_service
from app.services.script_service import inputs_for_week, script_hash, scripts_to_rewrite

DAY = "2026-12-12"
CHAT = "42"


@pytest.fixture()
def ctx(client_and_actors, tmp_path, monkeypatch: pytest.MonkeyPatch):
    """A plan with one script, and Telegram calls captured instead of sent."""
    client, actors = client_and_actors
    path = tmp_path / "2026-12.json"
    calls: list[tuple[str, dict]] = []

    def write(say: str) -> str:
        item = {
            "date": DAY,
            "title": "Tiền mặt",
            "script": {"lines": [{"say": say, "show": ""}], "duration_sec": 78},
            "review": {"status": "APPROVED"},  # an AI trying to approve its own script
        }
        path.write_text(json.dumps({"month": "2026-12", "items": [item]}), encoding="utf-8")
        return script_hash(item)

    def fake_api(token, method, **params):
        calls.append((method, params))

    monkeypatch.setattr(settings, "content_plan_dir", str(tmp_path))
    monkeypatch.setattr(settings, "telegram_bot_token", "x")
    monkeypatch.setattr(settings, "telegram_chat_id", CHAT)
    monkeypatch.setattr(telegram_service, "call_api", fake_api)
    monkeypatch.setattr(telegram_bot, "call_api", fake_api)

    class Ctx:
        sha = write("Xin chào")
        hdr = actors

        def rewrite(self, say: str) -> str:
            return write(say)

        def review(self):
            res = client.get("/api/content/2026-12", headers=actors["director_hdr"])
            return res.json()["items"][0]["review"]

        def post(self, decision, who="director", sha=None, note="", day=DAY):
            body = {"decision": decision, "script_sha256": sha or self.sha, "note": note}
            return client.post(f"/api/content/{day}/review", headers=actors[f"{who}_hdr"], json=body).status_code

        def press(self, action="ok", sender=CHAT, chat=CHAT, sha=None):
            data = f"{action}:{DAY}:{(sha or self.sha)[:16]}"
            message = {"message_id": 5, "chat": {"id": int(chat)}}
            self.update({"callback_query": {"id": "q", "from": {"id": int(sender)}, "message": message, "data": data}})

        def update(self, update):
            with actors["session_factory"]() as db:
                telegram_bot.handle_update(db, update)

        def texts(self):
            return [p["text"] for m, p in calls if m == "sendMessage"]

    Ctx.session_factory = staticmethod(actors["session_factory"])
    Ctx.calls = calls
    return Ctx()


def test_ai_cannot_approve_in_the_plan_file(ctx) -> None:
    assert ctx.review() is None


def test_approve_on_web_is_recorded_and_audited(ctx) -> None:
    assert ctx.post("APPROVED") == 204
    assert ctx.review()["status"] == "APPROVED"
    with ctx.session_factory() as db:
        assert db.scalar(select(AuditLog).where(AuditLog.action == "SCRIPT_APPROVED")) is not None


def test_only_the_director_can_review(ctx) -> None:
    assert ctx.post("APPROVED", who="agent") == 403
    assert ctx.post("APPROVED", who="admin") == 403
    assert ctx.review() is None


def test_bad_web_reviews_are_refused(ctx) -> None:
    assert ctx.post("REVISION_REQUIRED", note="  ") == 409
    assert ctx.post("APPROVED", sha="0" * 64) == 409
    assert ctx.post("APPROVED", day="2026-12-13") == 409
    assert ctx.post("APPROVED", day="2026-99-99") == 404
    assert ctx.review() is None


def test_changing_a_script_voids_its_approval(ctx) -> None:
    ctx.post("APPROVED")
    ctx.rewrite("Lời khác")
    assert ctx.review() is None


def test_sent_script_has_buttons_that_approve_it(ctx) -> None:
    notify.send_script(force=False, day=DAY)
    notify.send_script(force=False, day=DAY)
    assert len(ctx.calls) == 1
    ok, fix = ctx.calls[0][1]["reply_markup"]["inline_keyboard"][0]
    assert all(len(b["callback_data"].encode()) <= 64 for b in (ok, fix))
    message = {"message_id": 5, "chat": {"id": 42}}
    ctx.update({"callback_query": {"id": "q", "from": {"id": 42}, "message": message, "data": ok["callback_data"]}})
    assert ctx.review() == {"status": "APPROVED", "note": "", "channel": "telegram"}
    assert "Đã duyệt" in ctx.texts()[-1]


def test_rewritten_script_is_sent_again(ctx) -> None:
    notify.send_script(force=False, day=DAY)
    ctx.rewrite("Lời khác")
    notify.send_script(force=False, day=DAY)
    assert len(ctx.calls) == 2


def test_strangers_are_ignored(ctx) -> None:
    ctx.press(sender="99", chat="99")
    ctx.press(sender="99")
    ctx.press(chat="99")
    ctx.update({"message": {"text": "hi", "from": {"id": 99}, "chat": {"id": 99}}})
    assert ctx.review() is None and ctx.calls == []


def test_old_button_cannot_approve_a_new_script(ctx) -> None:
    ctx.rewrite("Lời khác")
    ctx.press()
    assert ctx.review() is None
    assert "viết lại" in ctx.texts()[-1]


def test_asking_for_changes_on_telegram(ctx) -> None:
    ctx.press("fix")
    assert ctx.review() is None
    question = ctx.texts()[-1]
    reply = {"text": question, "from": {"is_bot": True}}
    me = {"from": {"id": 42}, "chat": {"id": 42}}
    ctx.update({"message": {**me, "text": "Mở đầu hay hơn", "reply_to_message": reply}})
    assert ctx.review() == {"status": "REVISION_REQUIRED", "note": "Mở đầu hay hơn", "channel": "telegram"}
    with ctx.session_factory() as db:
        assert scripts_to_rewrite(db, date(2026, 12, 13)) == [
            {"date": DAY, "title": "Tiền mặt", "note": "Mở đầu hay hơn"}
        ]
    ctx.rewrite("Lời hay hơn")
    with ctx.session_factory() as db:
        assert scripts_to_rewrite(db, date(2026, 12, 13)) == []


def test_other_messages_are_kept_as_ideas_and_never_approve(ctx) -> None:
    saturday = 1797080400  # 2026-12-12 20:00 in Vietnam
    ctx.update({"message": {"text": "duyệt đi", "date": saturday, "from": {"id": 42}, "chat": {"id": 42}}})
    assert ctx.review() is None
    assert "14/12–20/12" in ctx.texts()[-1]
    with ctx.session_factory() as db:
        assert inputs_for_week(db, date(2026, 12, 14))[0]["text"] == "duyệt đi"


def test_ideas_from_strangers_are_ignored(ctx) -> None:
    ctx.update({"message": {"text": "ý tưởng", "date": 1797080400, "from": {"id": 99}, "chat": {"id": 99}}})
    with ctx.session_factory() as db:
        assert inputs_for_week(db, date(2026, 12, 14)) == []
    assert ctx.calls == []


def test_pressing_twice_records_once(ctx) -> None:
    ctx.press()
    ctx.press()
    with ctx.session_factory() as db:
        assert len(db.scalars(select(ScriptReview)).all()) == 1


def test_two_directors_must_use_the_web(ctx) -> None:
    with ctx.session_factory() as db:
        db.add(User(username="b", display_name="b", role="HUMAN_DIRECTOR"))
        db.commit()
    ctx.press()
    assert ctx.review() is None and "web" in ctx.texts()[-1]


def test_database_outage_is_reported(ctx, monkeypatch) -> None:
    def down(*args, **kwargs):
        raise OperationalError("x", {}, Exception("down"))

    monkeypatch.setattr(telegram_bot, "review_script", down)
    ctx.press()
    assert "Docker" in ctx.texts()[-1]


def test_one_bad_update_does_not_stop_the_bot(ctx, monkeypatch) -> None:
    updates = [{"update_id": 7, "callback_query": None, "message": 1}, {"update_id": 8}]
    monkeypatch.setattr(telegram_bot, "call_api", lambda *a, **kw: updates)
    assert telegram_bot.poll_once(ctx.session_factory, 0) == 9


def test_expired_button_still_counts(ctx, monkeypatch) -> None:
    def api(token, method, **params):
        if method == "answerCallbackQuery":
            raise telegram_service.TelegramError("query is too old")

    monkeypatch.setattr(telegram_bot, "call_api", api)
    ctx.press()
    assert ctx.review()["status"] == "APPROVED"
