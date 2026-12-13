"""Receive the Director's script decisions from Telegram.

Only the linked private chat is obeyed. Decisions go through script_service, the same as the Dashboard.
"""
import logging
import re
import threading
from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import User, UserRole
from app.services.script_service import (
    APPROVED,
    REVISION_REQUIRED,
    ScriptReviewError,
    review_script,
    save_input,
)
from app.services.telegram_service import TelegramError, call_api, is_configured, send_message

logger = logging.getLogger(__name__)

BUTTON = re.compile(r"(ok|fix):(\d{4}-\d{2}-\d{2}):([0-9a-f]{16})")
RULE_BUTTON = re.compile(r"rule:(ok|no):([0-9a-f-]{36})")  # Agent E proposals (ADR-0014)
NOTE_REF = re.compile(r"Mã: (\d{4}-\d{2}-\d{2})/([0-9a-f]{16})")
RETRY_SECONDS = 10

ERROR_TEXT = {
    "Script changed since it was read": "Kịch bản đã được viết lại. Hãy duyệt ở tin nhắn mới nhất hoặc trên web.",
    "Script not found": "Không tìm thấy kịch bản này.",
}


def _api(method: str, **params) -> None:
    call_api(settings.telegram_bot_token, method, **params)


def _try_api(method: str, **params) -> None:
    """For cosmetic calls: an old button cannot be answered, but its decision still counts."""
    try:
        _api(method, **params)
    except TelegramError as exc:
        logger.info("Telegram %s failed: %s", method, exc)


def _vi_day(day: str) -> str:
    year, month, dom = day.split("-")
    return f"{dom}/{month}/{year}"


def _decide(db: Session, day: str, sha256: str, status: str, note: str = "") -> bool:
    """Record a decision and tell the Director the outcome."""
    try:
        directors = db.scalars(
            select(User).where(User.role == UserRole.HUMAN_DIRECTOR.value, User.is_active.is_(True))
        ).all()
        if len(directors) != 1:  # the linked chat cannot say which one it is
            send_message("⚠️ Chưa lưu được. Hãy duyệt trên web.")
            return False
        item = review_script(
            db, actor=directors[0], day=day, sha256=sha256, status=status, channel="telegram", note=note
        )
    except ScriptReviewError as exc:
        send_message(f"⚠️ {ERROR_TEXT.get(str(exc), 'Chưa lưu được. Hãy duyệt trên web.')}")
        return False
    except (SQLAlchemyError, OSError, ValueError) as exc:
        db.rollback()
        logger.error("Could not save a Telegram decision: %s", type(exc).__name__)
        send_message("⚠️ Chưa lưu được vì hệ thống đang lỗi hoặc Docker đang tắt. Hãy thử lại sau.")
        return False
    if status == APPROVED:
        send_message(f"✅ Đã duyệt kịch bản {_vi_day(day)}: {item['title']}")
    else:
        send_message(f"✏️ Đã ghi yêu cầu sửa kịch bản {_vi_day(day)}. AI sẽ sửa trong khoảng 1 giờ (từ 7:30 đến 23:30) và gửi lại bạn duyệt.")
    return True


def _save_idea(db: Session, text: str, sent_at: int) -> None:
    received = datetime.fromtimestamp(sent_at, ZoneInfo("Asia/Ho_Chi_Minh"))
    try:
        week = save_input(db, text, received, "telegram")
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("Could not save an idea: %s", type(exc).__name__)
        send_message("⚠️ Chưa lưu được vì hệ thống đang lỗi hoặc Docker đang tắt. Hãy gửi lại sau.")
        return
    sunday = week - timedelta(days=1)
    send_message(
        f"📝 Đã nhận. AI sẽ dùng khi viết kịch bản tuần {week:%d/%m}–{week + timedelta(days=6):%d/%m}, "
        f"lúc 18:00 Chủ nhật {sunday:%d/%m}.\nĐể sửa kịch bản đã có, hãy bấm ✏️ Cần sửa dưới kịch bản đó."
    )


def handle_update(db: Session, update: dict) -> None:
    chat_id = settings.telegram_chat_id
    query = update.get("callback_query")
    if query:
        message = query.get("message", {})
        if str(query.get("from", {}).get("id")) != chat_id or str(message.get("chat", {}).get("id")) != chat_id:
            return
        _try_api("answerCallbackQuery", callback_query_id=query["id"])
        rule_match = RULE_BUTTON.fullmatch(query.get("data", ""))
        if rule_match:
            from app.learning.service import telegram_decide

            done, reply = telegram_decide(db, *rule_match.groups())
            send_message(reply)
            if done:
                _try_api("editMessageReplyMarkup", chat_id=chat_id, message_id=message["message_id"])
            return
        match = BUTTON.fullmatch(query.get("data", ""))
        if not match:
            return
        action, day, sha256 = match.groups()
        if action == "fix":
            _api(
                "sendMessage",
                chat_id=chat_id,
                text=f"✏️ Bạn muốn sửa gì ở kịch bản {_vi_day(day)}?\nHãy trả lời (Reply) tin nhắn này.\n\nMã: {day}/{sha256}",
                reply_markup={"force_reply": True, "input_field_placeholder": "Ví dụ: mở đầu hấp dẫn hơn"},
            )
        elif _decide(db, day, sha256, APPROVED):
            _try_api("editMessageReplyMarkup", chat_id=chat_id, message_id=message["message_id"])
        return

    message = update.get("message", {})
    chat = message.get("chat", {})
    if str(chat.get("id")) != chat_id or str(message.get("from", {}).get("id")) != chat_id:
        return
    text = message.get("text", "")
    replied = message.get("reply_to_message", {})
    ref = NOTE_REF.search(replied.get("text", "")) if replied.get("from", {}).get("is_bot") else None
    if ref and text.strip():
        _decide(db, *ref.groups(), REVISION_REQUIRED, text)
    elif text.strip() and not text.startswith("/"):
        _save_idea(db, text.strip(), message.get("date", 0))
    elif not text:
        send_message("Tôi chỉ đọc được chữ. Bạn có thể bấm micro trên bàn phím để nói thành chữ.")


def poll_once(session_factory: Callable[[], Session], offset: int) -> int:
    """Wait for updates, handle them, and return the next offset."""
    updates = call_api(
        settings.telegram_bot_token,
        "getUpdates",
        http_timeout=40,
        offset=offset,
        timeout=25,
        allowed_updates=["message", "callback_query"],
    )
    for update in updates:
        offset = update["update_id"] + 1
        try:
            with session_factory() as db:
                handle_update(db, update)
        except Exception as exc:  # one bad update must not stop the bot
            logger.error("Could not handle a Telegram update: %s", type(exc).__name__)
    return offset


def start(session_factory: Callable[[], Session]) -> threading.Event:
    """Poll in the background if Telegram is set up. Set the returned event to stop."""
    stop = threading.Event()

    def run() -> None:
        offset = 0
        while not stop.is_set():
            try:
                offset = poll_once(session_factory, offset)
            except TelegramError as exc:
                logger.warning("Telegram polling: %s", exc)
                stop.wait(RETRY_SECONDS)

    if is_configured():
        threading.Thread(target=run, name="telegram-bot", daemon=True).start()
    return stop
