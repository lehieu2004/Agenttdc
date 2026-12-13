"""Agent E, performance analysis (department 7, ADR-0014): the numbers of posted videos.

- TikTok: the Director downloads the analytics file (CSV) from the channel's own studio each week and
  drops it in VIDEO/So lieu/TikTok/. Code reads it. Nothing reads TikTok's pages.
- YouTube: the official YouTube Analytics reports, read-only, with a permission the Director gives once
  (`python -m app.cli youtube-connect`). The keys stay in .env, never in source code.

Every import is a new snapshot row (video_metrics, kept forever); the same video on the same day is
skipped, so importing a file twice changes nothing.
"""
import csv
import io
import json
import logging
import re
import secrets
import unicodedata
import urllib.parse
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import ScriptVersion
from app.learning.models import VideoMetric

logger = logging.getLogger(__name__)

TIKTOK, YOUTUBE = "TIKTOK", "YOUTUBE"
YT_SCOPES = "https://www.googleapis.com/auth/yt-analytics.readonly https://www.googleapis.com/auth/youtube.readonly"
YT_METRICS = "views,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained"


class MetricsError(Exception):
    """For the Director, in Vietnamese."""


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFD", str(text).lower()).replace("đ", "d")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9%]+", " ", text).strip()


# Header words as the studio may write them, in English or Vietnamese. Unknown columns are reported.
COLUMNS = {
    "post_id": ["video link", "link", "url", "video url", "video id", "id video", "lien ket video", "lien ket"],
    "title": ["video title", "title", "tieu de", "mo ta video", "video description", "caption", "mo ta"],
    "posted_on": ["post time", "posted on", "date posted", "ngay dang", "thoi gian dang", "create time", "publish time"],
    "views": ["video views", "views", "luot xem", "total views", "tong luot xem"],
    "avg_watch_sec": ["average watch time", "avg watch time", "thoi gian xem trung binh", "average time watched"],
    "completion_pct": ["watched full video", "full video watched rate", "completion rate", "ty le xem het",
                       "% xem het", "xem het video", "% watched full video"],
    "likes": ["likes", "luot thich", "total likes"],
    "comments": ["comments", "binh luan", "luot binh luan", "total comments"],
    "shares": ["shares", "luot chia se", "chia se", "total shares"],
    "new_followers": ["new followers", "nguoi theo doi moi", "followers gained", "luot theo doi moi"],
}
_LOOKUP = {_plain(name): field for field, names in COLUMNS.items() for name in names}


def _number(value: str, *, seconds: bool = False, percent: bool = False) -> float | None:
    text = str(value or "").strip().lower().replace("\u00a0", "")
    if not text or text in ("-", "--", "n/a"):
        return None
    if seconds and re.fullmatch(r"\d+:\d{1,2}(:\d{1,2})?", text):
        parts = [int(p) for p in text.split(":")]
        return float(sum(p * 60 ** i for i, p in enumerate(reversed(parts))))
    text = text.replace("%", "").replace("s", "").replace("giây", "").strip()
    mult = 1.0
    if text[-1:] in ("k", "m", "b"):
        mult = {"k": 1e3, "m": 1e6, "b": 1e9}[text[-1]]
        text = text[:-1]
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", text):  # thousands separators
        text = re.sub(r"[.,]", "", text)
    text = text.replace(",", ".")
    try:
        number = float(text) * mult
    except ValueError:
        raise MetricsError(f"không đọc được số “{value}”") from None
    if percent and 0 < number <= 1 and "%" not in str(value):
        number *= 100  # a share written 0.42
    return number


def _day(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    m = re.match(r"(\d{4}-\d{2}-\d{2})", text)
    if m:
        return m.group(1)
    for candidate in dict.fromkeys((text, text.split(" ")[0], text.split("T")[0])):
        for fmt in ("%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y", "%b %d, %Y", "%d %b %Y"):
            try:
                return datetime.strptime(candidate, fmt).date().isoformat()
            except ValueError:
                continue
    raise MetricsError(f"không đọc được ngày “{value}”")


def _match_script(db: Session, title: str) -> str:
    key = _plain(title)
    if not key:
        return ""
    for v in db.scalars(select(ScriptVersion).order_by(ScriptVersion.created_at.desc()).limit(500)):
        if v.title and _plain(v.title) == key:
            return v.script_date
    return ""


def _save(db: Session, row: dict[str, Any]) -> bool:
    exists = db.scalar(select(VideoMetric.id).where(VideoMetric.platform == row["platform"],
                                                    VideoMetric.post_id == row["post_id"],
                                                    VideoMetric.measured_on == row["measured_on"]))
    if exists:
        return False
    db.add(VideoMetric(**row))
    db.flush()  # a row repeated in the same file is then seen as a duplicate
    return True


def import_tiktok_file(db: Session, path: Path, measured_on: date) -> dict[str, Any]:
    """Read one CSV downloaded from TikTok's studio. Returns what was saved, skipped and refused."""
    if path.suffix.lower() != ".csv":
        return {"file": path.name, "saved": 0, "skipped": 0,
                "errors": ["Chỉ đọc được tệp CSV. Trên trang quản lý kênh TikTok, hãy chọn tải về dạng CSV."]}
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(text[:4000], delimiters=",;\t") if text.strip() else csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    fields = {h: _LOOKUP.get(_plain(h)) for h in (reader.fieldnames or [])}
    if "post_id" not in fields.values() and "title" not in fields.values():
        return {"file": path.name, "saved": 0, "skipped": 0,
                "errors": ["Không thấy cột đường dẫn video hay tiêu đề; tệp có thể không phải số liệu video TikTok."],
                "unknown_columns": [h for h, f in fields.items() if f is None]}
    saved = skipped = 0
    errors: list[str] = []
    for n, line in enumerate(reader, start=2):
        values = {fields[h]: v for h, v in line.items() if h in fields and fields[h]}
        try:
            post_id = (values.get("post_id") or values.get("title") or "").strip()
            if not post_id:
                raise MetricsError("thiếu đường dẫn hoặc tiêu đề video")
            row = {
                "platform": TIKTOK, "post_id": post_id[:128], "title": (values.get("title") or "").strip()[:500],
                "posted_on": _day(values.get("posted_on", "")), "measured_on": measured_on.isoformat(),
                "views": _int(values.get("views")), "avg_watch_sec": _number(values.get("avg_watch_sec", ""), seconds=True),
                "completion_pct": _number(values.get("completion_pct", ""), percent=True),
                "likes": _int(values.get("likes")), "comments": _int(values.get("comments")),
                "shares": _int(values.get("shares")), "new_followers": _int(values.get("new_followers")),
                "source": "TEP_TAI_TAY", "source_file": path.name,
            }
            row["script_date"] = _match_script(db, row["title"])
        except MetricsError as exc:
            errors.append(f"Dòng {n}: {exc}")
            continue
        if _save(db, row):
            saved += 1
        else:
            skipped += 1
    db.commit()
    return {"file": path.name, "saved": saved, "skipped": skipped, "errors": errors,
            "unknown_columns": [h for h, f in fields.items() if f is None]}


def _int(value: str | None) -> int | None:
    number = _number(value or "")
    return None if number is None else int(round(number))


def import_tiktok_folder(db: Session, measured_on: date) -> list[dict[str, Any]]:
    """Every file in the TikTok folder not read before (by file name)."""
    folder = Path(settings.tiktok_metrics_dir)
    if not folder.is_dir():
        return []
    done = set(db.scalars(select(VideoMetric.source_file).where(VideoMetric.platform == TIKTOK)).all())
    out = []
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.name not in done and not path.name.startswith("~"):
            out.append(import_tiktok_file(db, path, measured_on))
    return out


# ---- YouTube, official reports, read-only ------------------------------------------------------

def youtube_ready() -> bool:
    return bool(settings.youtube_client_id and settings.youtube_client_secret and settings.youtube_refresh_token)


def _access_token(client: httpx.Client) -> str:
    resp = client.post("https://oauth2.googleapis.com/token", data={
        "client_id": settings.youtube_client_id, "client_secret": settings.youtube_client_secret,
        "refresh_token": settings.youtube_refresh_token, "grant_type": "refresh_token"})
    if resp.status_code != 200:
        raise MetricsError("YouTube không cho dùng quyền đã cấp nữa; hãy chạy lại lệnh kết nối YouTube.")
    return resp.json()["access_token"]


def fetch_youtube(db: Session, today: date, client: httpx.Client | None = None) -> dict[str, Any]:
    """Lifetime numbers of every video of the Director's channel, one snapshot per video per day."""
    if not youtube_ready():
        return {"saved": 0, "skipped": 0, "errors": [], "not_connected": True}
    own = client is None
    client = client or httpx.Client(timeout=60)
    try:
        auth = {"Authorization": f"Bearer {_access_token(client)}"}
        resp = client.get("https://youtubeanalytics.googleapis.com/v2/reports", headers=auth, params={
            "ids": "channel==MINE", "startDate": "2020-01-01", "endDate": today.isoformat(),
            "metrics": YT_METRICS, "dimensions": "video", "sort": "-views", "maxResults": 200})
        if resp.status_code != 200:
            raise MetricsError(f"YouTube từ chối trả số liệu (mã {resp.status_code}).")
        report = resp.json()
        names = [h["name"] for h in report.get("columnHeaders", [])]
        rows = [dict(zip(names, r)) for r in report.get("rows", [])]
        info: dict[str, dict] = {}
        ids = [r["video"] for r in rows]
        for i in range(0, len(ids), 50):
            meta = client.get("https://www.googleapis.com/youtube/v3/videos", headers=auth,
                              params={"part": "snippet", "id": ",".join(ids[i:i + 50])})
            if meta.status_code == 200:
                info.update({v["id"]: v["snippet"] for v in meta.json().get("items", [])})
    except httpx.HTTPError as exc:
        raise MetricsError(f"Không kết nối được YouTube ({type(exc).__name__}).") from None
    finally:
        if own:
            client.close()
    saved = skipped = 0
    for r in rows:
        snippet = info.get(r["video"], {})
        title = snippet.get("title", "")
        row = {"platform": YOUTUBE, "post_id": r["video"], "title": title[:500],
               "posted_on": (snippet.get("publishedAt") or "")[:10], "measured_on": today.isoformat(),
               "views": int(r.get("views") or 0), "avg_watch_sec": float(r.get("averageViewDuration") or 0),
               "completion_pct": float(r.get("averageViewPercentage") or 0), "likes": int(r.get("likes") or 0),
               "comments": int(r.get("comments") or 0), "shares": int(r.get("shares") or 0),
               "new_followers": int(r.get("subscribersGained") or 0), "source": "YOUTUBE_ANALYTICS",
               "source_file": "", "script_date": _match_script(db, title)}
        if _save(db, row):
            saved += 1
        else:
            skipped += 1
    db.commit()
    return {"saved": saved, "skipped": skipped, "errors": []}


def youtube_connect(save_env, env_file: Path) -> None:
    """Run by the Director once, at the keyboard: give read-only access to the channel's numbers.

    Needs an OAuth client of type "Desktop app" made by the Director in Google Cloud (free), with the
    YouTube Analytics API and YouTube Data API turned on. Its id and secret are typed here, not stored
    in source code; the refresh token is written to .env by save_env.
    """
    import getpass
    import webbrowser

    client_id = input("Mã ứng dụng (Client ID) từ Google Cloud: ").strip()
    client_secret = getpass.getpass("Mật mã ứng dụng (Client secret), màn hình không hiện gì: ").strip()
    if not client_id.endswith(".apps.googleusercontent.com") or not client_secret:
        raise MetricsError("Mã ứng dụng không đúng dạng (phải kết thúc bằng .apps.googleusercontent.com).")
    state = secrets.token_urlsafe(16)
    got: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if query.get("state") == state:
                got.update(query)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("Xong. Có thể đóng trang này và quay lại cửa sổ lệnh.".encode())

        def log_message(self, *_):
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    redirect = f"http://127.0.0.1:{server.server_port}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": YT_SCOPES,
        "access_type": "offline", "prompt": "consent", "state": state})
    print("Trình duyệt sẽ mở trang đăng nhập Google. Hãy chọn đúng tài khoản của kênh YouTube và bấm Cho phép.")
    print("Nếu trình duyệt không tự mở, hãy chép đường dẫn này:\n" + url)
    webbrowser.open(url)
    server.timeout = 300
    server.handle_request()
    server.server_close()
    if "code" not in got:
        raise MetricsError("Không nhận được sự cho phép của Google (hết 5 phút hoặc bị từ chối).")
    resp = httpx.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": client_id, "client_secret": client_secret, "code": got["code"],
        "redirect_uri": redirect, "grant_type": "authorization_code"})
    token = resp.json().get("refresh_token") if resp.status_code == 200 else None
    if not token:
        raise MetricsError("Google không trả quyền dùng lâu dài; hãy thử lại.")
    save_env(env_file, {"YOUTUBE_CLIENT_ID": client_id, "YOUTUBE_CLIENT_SECRET": client_secret,
                        "YOUTUBE_REFRESH_TOKEN": token})
    print("Đã kết nối YouTube (chỉ đọc số liệu). Khởi động lại máy chủ để dùng.")


def summary(db: Session, since: str) -> dict[str, Any]:
    """Latest snapshot of each video posted or measured since a day, and simple totals. No conclusions."""
    rows = db.scalars(select(VideoMetric).where(VideoMetric.measured_on >= since)
                      .order_by(VideoMetric.measured_on.desc())).all()
    latest: dict[tuple[str, str], VideoMetric] = {}
    for r in rows:
        latest.setdefault((r.platform, r.post_id), r)
    videos = [{"platform": r.platform, "post_id": r.post_id, "title": r.title, "posted_on": r.posted_on,
               "script_date": r.script_date, "measured_on": r.measured_on, "views": r.views,
               "avg_watch_sec": r.avg_watch_sec, "completion_pct": r.completion_pct, "likes": r.likes,
               "comments": r.comments, "shares": r.shares, "new_followers": r.new_followers}
              for r in latest.values()]
    videos.sort(key=lambda v: -(v["views"] or 0))
    return {"videos": videos, "count": len(videos), "enough_to_compare": len(videos) >= 20,
            "youtube_connected": youtube_ready()}


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)
