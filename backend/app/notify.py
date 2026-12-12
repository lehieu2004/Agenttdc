"""Telegram commands. Run from backend/; they do not need the database.

    python -m app.notify setup                     connect a Telegram bot
    python -m app.notify script                    send today's script, once per version
    python -m app.notify script --date 2026-12-12  send another day's script
    python -m app.notify script --force            send it again
    python -m app.notify ideas [--start MONDAY]    send next week's suggestions (Saturday)
    python -m app.notify week [--start MONDAY]     send all of next week's scripts (Sunday)
"""
import argparse
import getpass
import json
import re
import secrets
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.services.script_service import (
    SHORT_HASH,
    find_item,
    is_day,
    load_plan,
    plan_path,
    record_version,
    script_hash,
    week_days,
)
from app.services.telegram_service import TelegramError, call_api, is_configured, send_message

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
START_WAIT_SECONDS = 300


def save_env(path: Path, values: dict[str, str]) -> None:
    """Set keys in a .env file, leaving every other line as it is."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    for key, value in values.items():
        lines = [line for line in lines if not re.match(rf"\s*{key}\s*=", line)]
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def find_chat_id(updates: list[dict], code: str) -> int | None:
    """Return the private chat that pressed Start on our one-time link."""
    for update in updates:
        message = update.get("message", {})
        chat = message.get("chat", {})
        if message.get("text") == f"/start {code}" and chat.get("type") == "private":
            return chat["id"]
    return None


def setup() -> None:
    token = getpass.getpass("Dán token của BotFather rồi nhấn Enter (màn hình không hiện gì): ").strip()
    if not re.fullmatch(r"\d+:[\w-]{30,}", token):
        sys.exit("Token không đúng dạng. Hãy chép lại cả dòng token trong tin nhắn của BotFather.")
    bot = call_api(token, "getMe")

    # Only the person who opens this link gets linked, not a stranger who finds the bot.
    code = secrets.token_hex(8)
    print(f"\nĐã tìm thấy bot: {bot['first_name']}")
    print(f"Mở link này rồi bấm START:\n\n  https://t.me/{bot['username']}?start={code}\n")
    print("Đang chờ bạn bấm START (tối đa 5 phút)...")

    deadline = time.monotonic() + START_WAIT_SECONDS
    offset = 0
    chat_id = None
    while chat_id is None and time.monotonic() < deadline:
        updates = call_api(token, "getUpdates", offset=offset)
        if updates:
            offset = updates[-1]["update_id"] + 1
            chat_id = find_chat_id(updates, code)
        else:
            time.sleep(2)
    if chat_id is None:
        sys.exit("Chưa thấy bạn bấm START. Hãy chạy lại lệnh này.")

    save_env(ENV_FILE, {"TELEGRAM_BOT_TOKEN": token, "TELEGRAM_CHAT_ID": str(chat_id)})
    settings.telegram_bot_token = token
    settings.telegram_chat_id = str(chat_id)
    send_message("✅ Đã kết nối TDC AI Enterprise. Kịch bản mỗi ngày sẽ được gửi vào đây.")
    print("Xong! Bạn vừa nhận được một tin nhắn trên Telegram.")


VN = ZoneInfo("Asia/Ho_Chi_Minh")
WEEKDAYS = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


class NotReady(Exception):
    """There is nothing to send yet."""


def _vi_date(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{WEEKDAYS[d.weekday()]} {d:%d/%m}"


def format_script(item: dict, sheet_url: str) -> str:
    script = item["script"]
    day = datetime.fromisoformat(item["date"]).strftime("%d/%m/%Y")
    says = "\n\n".join(line["say"] for line in script["lines"])
    head = f"🎬 Kịch bản {day}\n{item['title']}\nKhoảng {script['duration_sec']} giây"
    score = item.get("score") or {}
    if "total" in score:
        head += f" • Điểm {score['total']}/100"
    text = f"{head}\n\n{says}"
    if item.get("changes"):
        text += "\n\n✍️ Đã chỉnh từ ý của bạn:\n" + "\n".join(f"- {c}" for c in item["changes"])
    if score.get("missing"):
        text += f"\n\n⚠️ Cần bạn bổ sung: {score['missing']}"
    return f"{text}\n\nGoogle Sheet: {sheet_url}" if sheet_url else text


def open_db():
    """A database session. Replaced in tests so they never touch the real database."""
    from app.db.session import Base, SessionLocal, engine

    Base.metadata.create_all(bind=engine, tables=[Base.metadata.tables["script_versions"]])
    return SessionLocal()


def remember_sent(item: dict) -> None:
    """Keep the full text of the version just sent (ADR-0011). Sending never fails because of this:
    if the database is down, the version is still saved when the Director presses a button."""
    try:
        with open_db() as db:
            if record_version(db, item, captured_on="SENT"):
                db.commit()
    except Exception as exc:  # noqa: BLE001 - the message is already sent
        print(f"Chưa lưu được bản vừa gửi vào lịch sử ({type(exc).__name__}).", file=sys.stderr)


def send_day(day: str, force: bool = False) -> bool:
    """Send a day's script with approval buttons. False if this version was already sent."""
    plan = load_plan(day[:7])
    item = find_item(plan, day)
    if plan is None or item is None or not item.get("script"):
        raise NotReady(f"Ngày {day} chưa có kịch bản.")
    sha256 = script_hash(item)
    if item.get("notified_sha256") == sha256 and not force:
        return False
    ref = f"{day}:{sha256[:SHORT_HASH]}"
    send_message(
        format_script(item, plan.get("sheet_url", "")),
        buttons=[
            {"text": "✅ Duyệt", "callback_data": f"ok:{ref}"},
            {"text": "✏️ Cần sửa", "callback_data": f"fix:{ref}"},
        ],
    )
    item["notified_sha256"] = sha256
    item["notified_at"] = datetime.now(VN).isoformat(timespec="seconds")
    plan_path(day[:7]).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    remember_sent(item)
    return True


def _require_telegram() -> None:
    if not is_configured():
        sys.exit("Telegram chưa cài đặt. Chạy: python -m app.notify setup")


def _monday(value: str | None) -> date:
    if value is None:
        today = datetime.now(VN).date()
        return today + timedelta(days=7 - today.weekday())  # the coming Monday
    if not is_day(value) or date.fromisoformat(value).weekday() != 0:
        sys.exit("--start phải là một ngày Thứ Hai, dạng 2026-12-14.")
    return date.fromisoformat(value)


def send_script(force: bool, day: str | None = None) -> None:
    _require_telegram()
    if day is not None and not is_day(day):
        sys.exit("Ngày phải có dạng 2026-12-31.")
    try:
        sent = send_day(day or datetime.now(VN).date().isoformat(), force)
    except NotReady as exc:
        sys.exit(str(exc))
    print("Đã gửi kịch bản qua Telegram." if sent else "Kịch bản này đã gửi rồi.")


# Fields an idea has had since ADR-0011, besides title, hook, angle and why.
IDEA_FIELDS = ("evidence", "key_points", "duration_target_sec")
MISSING = "(thiếu)"


def format_short_idea(n: int, day: str, item: dict) -> str:
    """An idea written before ADR-0011."""
    block = f"{n}. {_vi_date(day)} • {item.get('pillar', '')}\n{item['title']}"
    if item.get("hook"):
        block += f"\nMở đầu: \"{item['hook']}\""
    if item.get("why"):
        block += f"\nVì sao tuần này: {item['why']}"
    return block


def _evidence_line(e: dict | str) -> str:
    if not isinstance(e, dict):
        return f"- {e}"
    line = f"- {e.get('text', '')}".rstrip()
    where = ", ".join(str(e[k]) for k in ("source", "date") if e.get(k))
    if where:
        line += f" ({where})"
    if e.get("fact_id"):
        line += f" [F:{e['fact_id']}]"
    elif e.get("source") or e.get("url"):
        line += " ⚠️ chưa qua kho"
    return line


def format_idea(n: int, day: str, item: dict) -> str:
    """An idea with the 7 parts the Director needs to choose (ADR-0011). Missing parts are shown."""
    def value(key: str) -> str:
        v = item.get(key)
        return str(v).strip() if v not in (None, "", []) else MISSING

    evidence = item.get("evidence") or []
    points = [str(p) for p in item.get("key_points") or [] if str(p).strip()]
    duration = item.get("duration_target_sec")
    lines = [
        f"{n}. {_vi_date(day)} • {item.get('pillar', '')}",
        f"📌 {value('title')}",
        f"Mở đầu: \"{item['hook']}\"" if item.get("hook") else f"Mở đầu: {MISSING}",
        "Số liệu căn cứ:" + ("\n" + "\n".join(_evidence_line(e) for e in evidence) if evidence else f" {MISSING}"),
        f"Góc khai thác: {value('angle')}",
        "Ý chính:" + ("\n" + "\n".join(f"- {p}" for p in points) if points else f" {MISSING}"),
        f"Thời lượng: khoảng {duration} giây" if duration else f"Thời lượng: {MISSING}",
        f"Vì sao tuần này: {value('why')}",
    ]
    return "\n".join(lines)


def send_ideas(start: str | None) -> None:
    """Send next week's suggestions and ask for the Director's ideas."""
    _require_telegram()
    monday = _monday(start)
    days = week_days(monday)
    items = [(d, find_item(load_plan(d[:7]), d)) for d in days]
    if not any(item for _, item in items):
        sys.exit("Tuần này chưa có gợi ý.")
    full = any(any(k in (item or {}) for k in IDEA_FIELDS) for _, item in items)
    blocks = [
        (format_idea if full else format_short_idea)(n, day, item)
        for n, (day, item) in enumerate(items, 1)
        if item is not None
    ]
    sunday = monday - timedelta(days=1)
    send_message(
        f"💡 Gợi ý video tuần {monday:%d/%m}–{monday + timedelta(days=6):%d/%m}\n\n"
        + "\n\n".join(blocks)
        + f"\n\nTrước 18:00 Chủ nhật {sunday:%d/%m}, bạn cứ nhắn cho tôi:\n"
        "- Giữ ý nào, đổi ý nào (ví dụ: \"Giữ 1, 3. Thứ Tư đổi sang chuyện đàm phán với nhà cung cấp\")\n"
        "- Hoặc bản nháp theo mẫu:\n"
        "Ngày quay:\nÝ chính:\nCâu chuyện / ví dụ thật:\nSố liệu (kèm nguồn):\nMuốn người xem làm gì:\n\n"
        "18:00 Chủ nhật AI viết xong cả 7 kịch bản. Bạn không nhắn gì thì AI tự viết theo gợi ý trên."
    )
    print("Đã gửi gợi ý tuần qua Telegram.")


def send_week(start: str | None) -> None:
    """Send every script of a week, each with approval buttons."""
    _require_telegram()
    monday = _monday(start)
    ready = [d for d in week_days(monday) if (find_item(load_plan(d[:7]), d) or {}).get("script")]
    if not ready:
        sys.exit("Tuần này chưa có kịch bản.")
    send_message(
        f"📅 Kịch bản tuần {monday:%d/%m}–{monday + timedelta(days=6):%d/%m}: đã viết {len(ready)}/7.\n"
        "Bấm ✅ Duyệt hoặc ✏️ Cần sửa dưới từng kịch bản. AI sửa trong khoảng 1 giờ, tới 23:30 tối nay."
    )
    sent = sum(send_day(d) for d in ready)
    print(f"Đã gửi {sent} kịch bản qua Telegram ({len(ready) - sent} bản đã gửi từ trước).")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m app.notify")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup")
    script = commands.add_parser("script")
    script.add_argument("--date")
    script.add_argument("--force", action="store_true")
    commands.add_parser("ideas").add_argument("--start")
    commands.add_parser("week").add_argument("--start")
    args = parser.parse_args()
    try:
        if args.command == "setup":
            setup()
        elif args.command == "script":
            send_script(args.force, args.date)
        elif args.command == "ideas":
            send_ideas(args.start)
        else:
            send_week(args.start)
    except TelegramError as exc:
        sys.exit(f"Lỗi Telegram: {exc}")


if __name__ == "__main__":
    main()
