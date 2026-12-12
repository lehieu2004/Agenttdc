"""Send Telegram messages. telegram_bot receives the Director's script decisions."""
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines contain the bot token

MAX_MESSAGE_LENGTH = 4000  # Telegram allows 4096


class TelegramError(Exception):
    """A Telegram failure whose message never contains the bot token."""


def call_api(token: str, method: str, http_timeout: float = 15.0, **params: Any) -> Any:
    """Call a Bot API method and return its result."""
    try:
        resp = httpx.post(f"https://api.telegram.org/bot{token}/{method}", json=params, timeout=http_timeout)
        body = resp.json()
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        # "from None": the original error can contain the URL, and so the token.
        raise TelegramError(f"Could not reach Telegram ({type(exc).__name__})") from None
    if not body.get("ok"):
        raise TelegramError(f"Telegram refused: {body.get('description', resp.status_code)}")
    return body["result"]


def is_configured() -> bool:
    return bool(settings.telegram_bot_token and settings.telegram_chat_id)


def split_message(text: str) -> list[str]:
    """Split long text at line breaks to fit Telegram's limit."""
    parts = []
    while len(text) > MAX_MESSAGE_LENGTH:
        cut = text.rfind("\n", 1, MAX_MESSAGE_LENGTH)
        cut = cut if cut > 0 else MAX_MESSAGE_LENGTH
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return [*parts, text]


def send_message(text: str, buttons: list[dict[str, str]] | None = None) -> None:
    """Send text, with a row of buttons under its last part."""
    parts = split_message(text)
    for i, part in enumerate(parts):
        extra = {"reply_markup": {"inline_keyboard": [buttons]}} if buttons and i == len(parts) - 1 else {}
        call_api(
            settings.telegram_bot_token,
            "sendMessage",
            chat_id=settings.telegram_chat_id,
            text=part,
            link_preview_options={"is_disabled": True},
            **extra,
        )


def notify_waiting_approval(title: str, version_id: str) -> None:
    """Tell the Director a product awaits approval. Never breaks the caller."""
    if not is_configured():
        return
    try:
        send_message(
            f"🔔 Có sản phẩm chờ duyệt\n\n{title}\nPhiên bản: {version_id}\n\n"
            f"Mở trên máy tính để duyệt: {settings.dashboard_url}"
        )
    except TelegramError as exc:
        logger.warning("Approval notification failed: %s", exc)
