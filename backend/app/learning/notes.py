"""Agent E, media research (department 2, ADR-0014): notes on how other channels make videos.

Learn the method, never copy the content:
- A note is written in our own words. A quoted run longer than 15 words is refused, and a note from
  Claude that repeats 11 words in a row of the video's speech is dropped.
- Sources are only what the Director gives: video files dropped in VIDEO/Video mẫu/ and links typed
  on the Dashboard. Nothing goes looking for channels or reads TikTok/YouTube pages.
- The speech heard in a sample is used once, to write the note, and never stored.
"""
import json
import re
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import User, UserRole
from app.learning.ai import ASPECTS, AiError, Studier
from app.learning.models import ChannelNote

MAX_QUOTE_WORDS = 15
MAX_COPIED_RUN = 10
VIDEO_TYPES = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
OPENING_SEC = 15
MAX_PER_RUN = 5

QUOTED = re.compile(r"[“\"«]([^”\"»]+)[”\"»]")


class NoteError(Exception):
    """For the Director, in Vietnamese."""


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def check_quotes(text: str) -> None:
    for quote in QUOTED.findall(text):
        if len(_words(quote)) > MAX_QUOTE_WORDS:
            raise NoteError(f"Trích nguyên văn quá {MAX_QUOTE_WORDS} chữ; hãy ghi lại bằng lời của mình.")


def copies_speech(note: str, speech: str) -> bool:
    """True when the note repeats more than MAX_COPIED_RUN words in a row of the speech."""
    n = MAX_COPIED_RUN + 1
    heard = _words(speech)
    runs = {" ".join(heard[i:i + n]) for i in range(len(heard) - n + 1)}
    said = _words(note)
    return any(" ".join(said[i:i + n]) in runs for i in range(len(said) - n + 1))


def add_note(db: Session, actor: User, *, aspect: str, observation: str, channel: str = "", link: str = "",
             sample_file: str = "", measurements: dict | None = None) -> ChannelNote:
    if actor.role not in (UserRole.LEARNING_AGENT.value, UserRole.HUMAN_DIRECTOR.value):
        raise NoteError("Chỉ Director hoặc Agent Học hỏi ghi chép kênh khác.")
    if aspect not in ASPECTS:
        raise NoteError("Phần học phải là: mở đầu, cách kể, nhịp dựng, cách trình bày hoặc khác.")
    observation = observation.strip()
    if not observation or len(observation) > 2000:
        raise NoteError("Nhận xét phải có chữ và không dài quá 2000 ký tự.")
    link = link.strip()
    if link and not re.match(r"https?://", link):
        raise NoteError("Đường dẫn phải bắt đầu bằng https://")
    check_quotes(observation)
    note = ChannelNote(channel=channel.strip()[:256], link=link[:1000], sample_file=sample_file, aspect=aspect,
                       observation=observation, measurements=json.dumps(measurements or {}, ensure_ascii=False),
                       written_by="DIRECTOR" if actor.role == UserRole.HUMAN_DIRECTOR.value else "AGENT_E",
                       created_by_id=actor.id)
    db.add(note)
    db.commit()
    return note


def note_out(n: ChannelNote) -> dict:
    return {"id": n.id, "channel": n.channel, "link": n.link, "sample_file": n.sample_file, "aspect": n.aspect,
            "observation": n.observation, "measurements": json.loads(n.measurements), "written_by": n.written_by,
            "created_at": n.created_at.isoformat()}


# ---- studying a sample video -------------------------------------------------------------------

def measure(path: Path) -> dict[str, Any]:
    """Duration, cuts, loudness: the same kind of numbers Agent C keeps for our own videos."""
    from app.video import render

    info = render.probe(path)
    proc = render.ffmpeg("-i", str(path), "-an", "-vf", "select='gt(scene,0.3)',showinfo", "-f", "null", "-")
    cuts = len(re.findall(r"pts_time:", proc.stderr))
    minutes = max(info.duration / 60, 1e-6)
    out = {"thoi_luong_giay": round(info.duration, 1), "khung": f"{info.width}x{info.height}",
           "so_lan_cat": cuts, "lan_cat_moi_phut": round(cuts / minutes, 1),
           "do_dai_trung_binh_canh_giay": round(info.duration / (cuts + 1), 2)}
    if info.has_audio:
        out.update(render.measure_loudness(path))
    return out


def opening_speech(path: Path) -> str:
    """Words said in the first seconds, heard on this computer (same tool as Agent C). Not stored."""
    from app.video import render, speech

    work = Path(tempfile.mkdtemp(prefix="hoc-hoi-"))
    try:
        wav = work / "mo-dau.wav"
        render.ffmpeg("-t", str(OPENING_SEC), "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav))
        return " ".join(w.text for w in speech.recognize(wav, 0))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def study_folder(
    db: Session,
    actor: User,
    studier: Studier,
    measurer: Callable[[Path], dict] = measure,
    listener: Callable[[Path], str] = opening_speech,
) -> list[dict[str, Any]]:
    """Study sample videos not studied yet (at most MAX_PER_RUN a run). One result per file."""
    folder = Path(settings.sample_video_dir)
    if not folder.is_dir():
        return []
    done = set(db.scalars(select(ChannelNote.sample_file).where(ChannelNote.sample_file != "")).all())
    files = [p for p in sorted(folder.rglob("*")) if p.suffix.lower() in VIDEO_TYPES and p.is_file()]
    results = []
    for path in [p for p in files if str(p.relative_to(folder)) not in done][:MAX_PER_RUN]:
        name = str(path.relative_to(folder))
        try:
            numbers = measurer(path)
        except Exception as exc:  # a broken file must not stop the weekly run
            results.append({"file": name, "error": f"không đo được ({type(exc).__name__})"})
            continue
        try:
            heard = listener(path)
        except Exception:
            heard = ""
        try:
            notes = studier({"so_do": numbers, "loi_mo_dau": heard, "ten_tep": path.name})
        except AiError as exc:
            results.append({"file": name, "error": str(exc)})
            continue
        saved = dropped = 0
        for n in notes:
            text = str(n.get("nhan_xet", "")).strip()
            if not text or copies_speech(text, heard):
                dropped += 1
                continue
            try:
                add_note(db, actor, aspect=str(n.get("phan", "KHAC")), observation=text,
                         channel=path.parent.name if path.parent != folder else "", sample_file=name,
                         measurements=numbers)
                saved += 1
            except NoteError:
                dropped += 1
        if saved == 0:  # remember the file anyway, so it is not studied every week
            add_note(db, actor, aspect="KHAC", observation="Đã xem; chưa rút được cách làm nào đáng ghi.",
                     sample_file=name, measurements=numbers)
        results.append({"file": name, "saved": saved, "dropped": dropped})
    return results
