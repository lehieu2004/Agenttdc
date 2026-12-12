"""Phrase lists and the end-of-video notice, read from the editing handbook (ADR-0013).

One source for Agent B, C and D: sections 12 (banned), 13 (needs a human look) and 14 (notice) of
docs/06-content/so-tay-bien-tap.md. Only the Director changes that file.
"""
import hashlib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings


@dataclass(frozen=True)
class Rules:
    banned: tuple[str, ...]
    review: tuple[str, ...]
    disclaimer: str
    version: str  # sha256 of the three sections, so a report says which lists it used


def _section(text: str, title: str) -> str:
    m = re.search(rf"^##[^\n]*{re.escape(title)}[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def _quoted(section: str) -> tuple[str, ...]:
    return tuple(re.findall(r'^\s*-\s*"([^"]+)"', section, re.M))


def load(path: str | None = None) -> Rules:
    try:
        text = Path(path or settings.content_handbook_path).read_text(encoding="utf-8")
    except OSError:
        return Rules((), (), "", "")
    banned = _quoted(_section(text, "Câu cấm"))
    review = _quoted(_section(text, "Câu cần người xem"))
    notice = _quoted(_section(text, "Câu lưu ý cuối video"))
    disclaimer = notice[0] if notice else ""
    digest = hashlib.sha256(
        "\n".join(["|".join(banned), "|".join(review), disclaimer]).encode("utf-8")
    ).hexdigest()
    return Rules(banned, review, disclaimer, digest)


def disclaimer() -> str:
    return load().disclaimer


# ---- matching ----------------------------------------------------------------------------------

def plain(text: str) -> str:
    """Lower case, one space between words, punctuation dropped; accents kept."""
    text = unicodedata.normalize("NFC", text).lower()
    return " ".join(re.findall(r"[^\W_]+", text, re.UNICODE))


def no_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", plain(text)).replace("đ", "d")
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def find(phrase: str, text: str) -> str | None:
    """'exact' when the phrase is there as words, 'no_accents' when only without accents, else None."""
    if f" {plain(phrase)} " in f" {plain(text)} ":
        return "exact"
    if f" {no_accents(phrase)} " in f" {no_accents(text)} ":
        return "no_accents"
    return None
