import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app import notify
from app.core.config import settings
from app.services import telegram_service
from app.services.script_service import target_week

VN = ZoneInfo("Asia/Ho_Chi_Minh")


@pytest.mark.parametrize(
    ("sent", "week"),
    [
        ("2026-12-12 20:00", "2026-12-14"),  # Saturday: next week
        ("2026-12-13 17:59", "2026-12-14"),  # Sunday before the scripts are written
        ("2026-12-13 18:00", "2026-12-21"),  # too late: the week after
        ("2026-12-14 09:00", "2026-12-21"),  # Monday: next week
    ],
)
def test_ideas_go_to_the_right_week(sent, week) -> None:
    assert target_week(datetime.fromisoformat(sent).replace(tzinfo=VN)).isoformat() == week


@pytest.fixture()
def week(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """A week spanning two months: Mon 28/12/2026 to Sun 03/01/2027."""
    sent: list[dict] = []
    monkeypatch.setattr(settings, "content_plan_dir", str(tmp_path))
    monkeypatch.setattr(settings, "telegram_bot_token", "x")
    monkeypatch.setattr(settings, "telegram_chat_id", "42")
    monkeypatch.setattr(telegram_service, "call_api", lambda *a, **kw: sent.append(kw))

    def item(day, script=True):
        it = {"date": day, "pillar": "Kiến thức", "title": f"Video {day}", "hook": "Câu mở", "why": "Cuối năm"}
        if script:
            it["script"] = {"lines": [{"say": "Xin chào", "show": ""}], "duration_sec": 80}
            it["score"] = {"total": 86, "missing": "chuyện thật"}
            it["changes"] = ["Rút gọn câu mở"]
        return it

    dec = [item(f"2026-12-{d}") for d in (28, 29, 30, 31)]
    jan = [item("2027-01-01"), item("2027-01-02"), item("2027-01-03", script=False)]
    (tmp_path / "2026-12.json").write_text(json.dumps({"items": dec}), encoding="utf-8")
    (tmp_path / "2027-01.json").write_text(json.dumps({"items": jan}), encoding="utf-8")
    return sent


def test_ideas_cover_the_whole_week(week) -> None:
    notify.send_ideas("2026-12-28")
    text = week[0]["text"]
    assert len(week) == 1 and "28/12–03/01" in text and "Chủ nhật 27/12" in text
    assert all(f"Video {d}" in text for d in ("2026-12-28", "2027-01-03"))


def test_week_sends_each_script_once_with_score(week) -> None:
    notify.send_week("2026-12-28")
    assert "6/7" in week[0]["text"]
    scripts = week[1:]
    assert len(scripts) == 6 and all("reply_markup" in m for m in scripts)
    assert "Điểm 86/100" in scripts[0]["text"] and "Rút gọn câu mở" in scripts[0]["text"]
    assert "chuyện thật" in scripts[0]["text"]
    notify.send_week("2026-12-28")
    assert len(week) == 8  # only the summary again


def test_start_must_be_a_monday(week) -> None:
    with pytest.raises(SystemExit):
        notify.send_week("2026-12-29")
