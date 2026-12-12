"""Fetch documents only from allowed sources, politely, and keep the original bytes."""
import hashlib
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.market.models import USABLE_TERMS, MarketRawItem, MarketSource
from app.market.verification import host_allowed
from app.services.storage_service import upload_media_artifact

USER_AGENT = "TDC-MarketData/0.1"  # generic: no personal details
MAX_BYTES = 20 * 1024 * 1024


class FetchRefused(Exception):
    """The fetch was not attempted because a rule forbids it."""


@dataclass
class Fetched:
    url: str
    content: bytes
    content_type: str


class _TextExtractor(HTMLParser):
    """Visible text of an HTML page, one chunk per element, scripts and styles dropped."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs) -> None:
        if tag in ("script", "style", "template", "svg"):
            self._skip += 1

    def handle_endtag(self, tag) -> None:
        if tag in ("script", "style", "template", "svg") and self._skip:
            self._skip -= 1

    def handle_data(self, data) -> None:
        if not self._skip and data.strip():
            self.parts.append(data.strip())


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    return " ".join(parser.parts)


def extract_text(content: bytes, content_type: str) -> str:
    """Text used to check that a number really is in the document."""
    kind = content_type.lower()
    if "pdf" in kind or content.startswith(b"%PDF"):
        try:
            from pypdf import PdfReader  # optional: pip install pypdf
        except ImportError:
            return ""  # facts from this document stay RAW until the text can be read
        reader = PdfReader(BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    text = content.decode("utf-8", errors="replace")
    return html_to_text(text) if "html" in kind or text.lstrip().startswith("<") else text


class Fetcher:
    """One instance per run, so robots.txt is read once per host."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=30.0, follow_redirects=False
        )
        self._robots: dict[str, RobotFileParser] = {}

    def _robots_allow(self, url: str) -> bool:
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            parser = RobotFileParser()
            try:
                resp = self.client.get(f"{base}/robots.txt")
                lines = resp.text.splitlines() if resp.status_code == 200 else []
            except httpx.HTTPError:
                lines = []
            parser.parse(lines)
            self._robots[base] = parser
        return self._robots[base].can_fetch(USER_AGENT, url)

    def _check(self, source: MarketSource, url: str) -> None:
        if source.terms_status not in USABLE_TERMS:
            raise FetchRefused(f"Nguồn {source.code} chưa được phép dùng ({source.terms_status})")
        if not host_allowed(url, source.domain_list()):
            raise FetchRefused(f"{url} không thuộc tên miền được phép của {source.code}")
        if not self._robots_allow(url):
            raise FetchRefused(f"robots.txt của trang không cho phép đọc {url}")

    def exists(self, source: MarketSource, url: str) -> bool:
        """Ask whether a file is there without downloading it (same rules as fetch)."""
        self._check(source, url)
        try:
            return self.client.head(url).status_code == 200
        except httpx.HTTPError:
            return False

    def fetch(self, source: MarketSource, url: str) -> Fetched:
        self._check(source, url)
        resp = self.client.get(url)
        if resp.is_redirect:
            target = resp.headers.get("location", "")
            raise FetchRefused(f"Trang chuyển hướng sang {target}; thêm đường dẫn đích vào cấu hình nếu hợp lệ")
        resp.raise_for_status()
        if len(resp.content) > MAX_BYTES:
            raise FetchRefused("Tài liệu quá lớn")
        return Fetched(url=url, content=resp.content, content_type=resp.headers.get("content-type", ""))


def store_raw(
    db: Session, *, source: MarketSource, fetched: Fetched, published_at: datetime | None = None
) -> tuple[MarketRawItem, bool]:
    """Keep the original document once. Returns (item, created)."""
    sha256 = hashlib.sha256(fetched.content).hexdigest()
    existing = db.scalar(select(MarketRawItem).where(MarketRawItem.content_sha256 == sha256))
    if existing is not None:
        return existing, False
    suffix = ".pdf" if "pdf" in fetched.content_type else ".html" if "html" in fetched.content_type else ".txt"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"doc{suffix}"
        path.write_bytes(fetched.content)
        uri = upload_media_artifact(
            path, f"market/raw/{source.code}/{sha256}{suffix}", fetched.content_type or "application/octet-stream"
        )
    item = MarketRawItem(
        source_code=source.code,
        url=fetched.url,
        content_type=fetched.content_type,
        content_sha256=sha256,
        storage_uri=uri,
        text_content=extract_text(fetched.content, fetched.content_type),
        published_at=published_at,
        collected_at=datetime.now(timezone.utc),
    )
    db.add(item)
    db.commit()
    return item, True
