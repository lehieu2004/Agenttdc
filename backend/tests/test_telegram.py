import json
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest

from app import notify
from app.core.config import settings
from app.services import telegram_service

TOKEN = "123456:" + "a" * 35


@pytest.fixture()
def sent(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Configure Telegram and capture messages instead of sending them."""
    messages: list[str] = []
    monkeypatch.setattr(settings, "telegram_bot_token", TOKEN)
    monkeypatch.setattr(settings, "telegram_chat_id", "42")
    monkeypatch.setattr(telegram_service, "call_api", lambda *a, **kw: messages.append(kw["text"]))
    return messages


@pytest.fixture()
def todays_plan(tmp_path, monkeypatch: pytest.MonkeyPatch):
    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date().isoformat()
    item = {"date": today, "title": "Tiền mặt", "script": {"lines": [{"say": "Xin chào", "show": ""}], "duration_sec": 78}}
    path = tmp_path / f"{today[:7]}.json"
    path.write_text(json.dumps({"sheet_url": "https://sheet", "items": [item]}), encoding="utf-8")
    monkeypatch.setattr(settings, "content_plan_dir", str(tmp_path))
    return path


def test_script_is_sent_once(sent, todays_plan) -> None:
    notify.send_script(force=False)
    notify.send_script(force=False)
    assert len(sent) == 1
    assert all(part in sent[0] for part in ("Tiền mặt", "78 giây", "Xin chào", "https://sheet"))
    notify.send_script(force=True)
    assert len(sent) == 2


def test_failed_send_is_retried_later(sent, todays_plan, monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise telegram_service.TelegramError("down")

    monkeypatch.setattr(notify, "send_message", fail)
    with pytest.raises(telegram_service.TelegramError):
        notify.send_script(force=False)
    assert "notified_at" not in todays_plan.read_text(encoding="utf-8")


def test_director_is_told_when_approval_is_waiting(client_and_actors, sent) -> None:
    client, actors = client_and_actors
    settings.telegram_bot_token = TOKEN  # client fixture turns it off
    payload = {"title": "Poster Tết", "department_id": actors["dept_id"], "target_scope": "image_poster_thumb"}
    task = client.post("/api/tasks", headers=actors["director_hdr"], json=payload).json()
    res = client.post(f"/api/media/tasks/{task['id']}/produce", headers=actors["agent_hdr"])
    assert res.status_code == 201
    assert len(sent) == 1 and "Poster Tết" in sent[0]


def test_telegram_failure_never_breaks_approval(sent, monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise telegram_service.TelegramError("down")

    monkeypatch.setattr(telegram_service, "call_api", fail)
    telegram_service.notify_waiting_approval("x", "v1")


def test_errors_never_reveal_the_token(monkeypatch) -> None:
    def fail(url, **kwargs):
        raise httpx.ConnectError(f"cannot reach {url}")

    monkeypatch.setattr(telegram_service.httpx, "post", fail)
    with pytest.raises(telegram_service.TelegramError) as caught:
        telegram_service.call_api(TOKEN, "getMe")
    assert TOKEN not in str(caught.value)
    assert caught.value.__cause__ is None and caught.value.__suppress_context__


def test_only_the_one_time_link_connects_a_chat() -> None:
    def start(text, chat_type="private"):
        return {"message": {"text": text, "chat": {"id": 7, "type": chat_type}}}

    assert notify.find_chat_id([start("/start"), start("/start wrong"), start("/start abc", "group")], "abc") is None
    assert notify.find_chat_id([start("/start wrong"), start("/start abc")], "abc") == 7


def test_saving_settings_keeps_other_lines(tmp_path) -> None:
    env = tmp_path / ".env"
    env.write_text("# note\nAPP_ENV=development\nTELEGRAM_CHAT_ID=old\n", encoding="utf-8")
    notify.save_env(env, {"TELEGRAM_CHAT_ID": "new"})
    assert env.read_text(encoding="utf-8") == "# note\nAPP_ENV=development\nTELEGRAM_CHAT_ID=new\n"


def test_long_messages_are_split() -> None:
    text = "\n".join(["dòng"] * 2000)
    parts = telegram_service.split_message(text)
    assert max(map(len, parts)) <= telegram_service.MAX_MESSAGE_LENGTH
    assert "\n".join(parts) == text
