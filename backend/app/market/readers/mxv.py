"""Read settlement prices from the price tape on MXV's public pages.

Only items whose title says "Giá thanh toán phiên DD/MM/YYYY" are read: those are end-of-session
settlement prices. Items without that title may be intraday prices and are skipped.
MXV's robots.txt forbids /api/, so this reads the public HTML and nothing else.
"""
import re
from datetime import datetime
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

from app.market.verification import Candidate

VN = ZoneInfo("Asia/Ho_Chi_Minh")
_SESSION = re.compile(r"Giá thanh toán phiên (\d{2})/(\d{2})/(\d{4})")
_CODE = re.compile(r"/chi-tiet/([A-Z0-9]+)$")
_CONTRACT = re.compile(r"(\d{2}/\d{4})\s*$")


class _TapeParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.items: list[dict] = []
        self._current: dict | None = None
        self._field: str | None = None

    def handle_starttag(self, tag, attrs) -> None:
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if tag == "a" and "s2-tape__item--market" in classes:
            self._current = {"title": a.get("title") or "", "href": a.get("href") or ""}
        elif self._current is not None and "s2-tape__name" in classes:
            self._field = "name"
        elif self._current is not None and "s2-tape__price" in classes:
            self._field = "price"

    def handle_endtag(self, tag) -> None:
        if tag == "a" and self._current is not None:
            self.items.append(self._current)
            self._current = None
        if tag in ("span", "strong"):
            self._field = None

    def handle_data(self, data) -> None:
        if self._current is not None and self._field:
            self._current[self._field] = self._current.get(self._field, "") + data.strip()


def read_price_tape(html: str, unit_by_mxv_code: dict[str, tuple[str, str]]) -> list[Candidate]:
    """unit_by_mxv_code maps an MXV code to (commodity code, unit) for the commodities we follow."""
    parser = _TapeParser()
    parser.feed(html)
    seen: set[str] = set()
    candidates: list[Candidate] = []
    for item in parser.items:
        session = _SESSION.search(item["title"])
        code = _CODE.search(item["href"])
        if not session or not code or not item.get("name") or not item.get("price"):
            continue
        mxv_code = code.group(1)
        if mxv_code in seen or mxv_code not in unit_by_mxv_code:
            continue  # the tape repeats itself for scrolling
        seen.add(mxv_code)
        day, month, year = session.groups()
        session_day = f"{year}-{month}-{day}"
        commodity_code, unit = unit_by_mxv_code[mxv_code]
        contract = _CONTRACT.search(item["name"])
        candidates.append(
            Candidate(
                commodity_code=commodity_code,
                metric="settlement_price",
                value_text=item["price"],
                unit=unit,
                period=session_day,
                release=session_day,
                excerpt=f"{item['name']} {item['price']}",
                detail=f"Hợp đồng {contract.group(1)}, giá thanh toán phiên" if contract else "Giá thanh toán phiên",
                event_at=datetime(int(year), int(month), int(day), tzinfo=VN),
                decimal=",",
            )
        )
    return candidates
