"""FFmpeg work for Agent C: read footage, cut, clean the voice, draw subtitles and graphics, measure.

Footage is only ever opened for reading; everything written goes to the work folder.
"""
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings
from app.services.media_pipeline import find_ffmpeg_binary
from app.video import standard as std
from app.video.align import Cue, Segment

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg"}


class RenderError(RuntimeError):
    pass


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RenderError(f"{Path(args[0]).name} lỗi: {proc.stderr[-1500:]}")
    return proc


def ffmpeg(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return _run([find_ffmpeg_binary("ffmpeg"), "-hide_banner", "-nostdin", "-y", *args], cwd=cwd)


@dataclass
class ClipInfo:
    path: Path
    duration: float
    width: int
    height: int
    has_audio: bool

    @property
    def landscape(self) -> bool:
        return self.width > self.height


def probe(path: Path) -> ClipInfo:
    proc = _run([find_ffmpeg_binary("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    data = json.loads(proc.stdout)
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    if video is None:
        raise RenderError(f"{path.name} không có hình.")
    w, h = int(video["width"]), int(video["height"])
    rotation = 0
    for side in video.get("side_data_list", []):
        rotation = int(side.get("rotation", rotation) or 0)
    rotation = int(video.get("tags", {}).get("rotate", rotation) or 0)
    if abs(rotation) % 180 == 90:  # phones store portrait as landscape + rotation; FFmpeg turns it
        w, h = h, w
    return ClipInfo(
        path=path,
        duration=float(data["format"]["duration"]),
        width=w,
        height=h,
        has_audio=any(s["codec_type"] == "audio" for s in data["streams"]),
    )


def list_clips(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS)


def list_inserts(folder: Path) -> dict[int, Path]:
    """Pictures in chen/, named by script line: 03.png goes with line 3."""
    out: dict[int, Path] = {}
    chen = folder / "chen"
    if chen.is_dir():
        for p in sorted(chen.iterdir()):
            if p.suffix.lower() in IMAGE_EXTS and p.stem.isdigit():
                out[int(p.stem)] = p
    return out


def extract_speech_audio(clip: Path, out: Path) -> None:
    ffmpeg("-i", str(clip), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(out))


def _video_filter(zoom: bool) -> str:
    w, h = (round(std.WIDTH * std.ZOOM / 2) * 2, round(std.HEIGHT * std.ZOOM / 2) * 2) if zoom else (std.WIDTH, std.HEIGHT)
    return (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={std.WIDTH}:{std.HEIGHT},"
            f"fps={std.FPS},setsar=1,format=yuv420p")


def cut_segments(clips: list[ClipInfo], segments: list[Segment], work: Path, zoom: bool) -> Path:
    """Each kept piece to its own file (same size, frame rate, sound), then joined in order."""
    names = []
    for i, seg in enumerate(segments):
        name = f"seg_{i:03d}.mkv"
        clip = clips[seg.clip]
        args = ["-ss", f"{seg.start:.3f}", "-t", f"{seg.length:.3f}", "-i", str(clip.path)]
        if not clip.has_audio:
            args += ["-f", "lavfi", "-t", f"{seg.length:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        args += ["-vf", _video_filter(zoom and i % 2 == 1)]
        args += ["-map", "0:v:0", "-map", "0:a:0" if clip.has_audio else "1:a:0"]
        args += ["-af", "aresample=48000,aformat=channel_layouts=stereo",
                 "-c:v", "libx264", "-preset", settings.video_preset, "-crf", "16",
                 "-c:a", "pcm_s16le", "-shortest", name]
        ffmpeg(*args, cwd=work)
        names.append(name)
    (work / "join.txt").write_text("".join(f"file '{n}'\n" for n in names), encoding="utf-8")
    ffmpeg("-f", "concat", "-safe", "0", "-i", "join.txt", "-c", "copy", "joined.mkv", cwd=work)
    return work / "joined.mkv"


def voice_chain(denoise: str) -> str:
    """Clean the real voice (standard 9.1). No pitch or speed change, no voice replacement."""
    steps = ["highpass=f=80"]
    nr = std.DENOISE_LEVELS[denoise]
    if nr:
        steps.append(f"afftdn=nr={nr}:nf=-50:tn=1")
    steps += [
        "deesser=i=0.3",
        "equalizer=f=3000:t=o:w=1:g=2",
        "equalizer=f=300:t=o:w=1:g=-2",
        "acompressor=threshold=-18dB:ratio=3:attack=5:release=100:makeup=2",
    ]
    return ",".join(steps)


def measure_loudnorm(joined: Path, chain: str) -> dict:
    proc = ffmpeg("-i", str(joined), "-vn", "-af",
                  f"{chain},loudnorm=I={std.LOUDNESS_LUFS}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-")
    found = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr)
    if not found:
        raise RenderError("Không đo được độ to.")
    return json.loads(found[-1])


def _ass_color(hex_rgb: str, alpha: int = 0) -> str:
    r, g, b = hex_rgb[1:3], hex_rgb[3:5], hex_rgb[5:7]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def _ass_time(t: float) -> str:
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def _wrap(text: str, max_chars: int) -> str:
    words, rows, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            rows.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    rows.append(cur)
    return r"\N".join(rows)


@dataclass
class Overlay:
    kind: str  # BIG, NOTE or LEGAL (end-of-video notice)
    text: str
    start: float
    end: float


def write_ass(path: Path, cues: list[Cue], overlays: list[Overlay], sub_size: int, sub_bottom: int) -> None:
    white, yellow = _ass_color(std.SUB_COLOR), _ass_color(std.HIGHLIGHT_COLOR)
    black, box = _ass_color("#000000"), _ass_color("#000000", alpha=0x66)
    left, right = std.SAFE_X[0], std.WIDTH - std.SAFE_X[1]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {std.WIDTH}
PlayResY: {std.HEIGHT}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{std.SUB_FONT},{sub_size},{white},{white},{black},{box},1,0,0,0,100,100,0,0,1,{std.SUB_OUTLINE},1,2,{left},{right},{sub_bottom},1
Style: Big,{std.SUB_FONT},{std.BIG_TEXT_SIZE},{white},{white},{box},{box},1,0,0,0,100,100,0,0,3,18,0,8,{left},{right},{std.BIG_TEXT_TOP},1
Style: Note,{std.SUB_FONT},{std.NOTE_TEXT_SIZE},{white},{white},{black},{box},1,0,0,0,100,100,0,0,1,3,0,7,{left},{right},170,1
Style: Legal,{std.SUB_FONT},{std.LEGAL_TEXT_SIZE},{white},{white},{box},{box},0,0,0,0,100,100,0,0,3,14,0,8,{left},{right},{std.LEGAL_TOP},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for c in cues:
        rows = []
        for row in c.rows:
            parts = []
            for w in row:
                t = _escape(w.text)
                parts.append(f"{{\\c{yellow}&}}{t}{{\\c{white}&}}" if w.highlight else t)
            rows.append(" ".join(parts))
        lines.append(f"Dialogue: 2,{_ass_time(c.start)},{_ass_time(c.end)},Sub,,0,0,0,,{r'\N'.join(rows)}")
    for o in overlays:
        if o.kind == "BIG":
            text = r"{\fad(200,0)}" + _wrap(_escape(o.text), 16)
            lines.append(f"Dialogue: 1,{_ass_time(o.start)},{_ass_time(o.end)},Big,,0,0,0,,{text}")
        elif o.kind == "LEGAL":
            text = _wrap(_escape(o.text), 40)
            lines.append(f"Dialogue: 1,{_ass_time(o.start)},{_ass_time(o.end)},Legal,,0,0,0,,{text}")
        else:
            lines.append(f"Dialogue: 1,{_ass_time(o.start)},{_ass_time(o.end)},Note,,0,0,0,,{_escape(o.text)}")
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


@dataclass
class Insert:
    path: Path
    start: float
    end: float


def final_render(
    joined: Path, work: Path, inserts: list[Insert], chain: str, loud: dict, out_name: str
) -> Path:
    """Pictures, then subtitles and big text on top; cleaned voice at -14 LUFS."""
    fonts = work / "fonts"
    fonts.mkdir(exist_ok=True)
    font = FONT_DIR / std.SUB_FONT_FILE
    if font.exists():
        shutil.copy2(font, fonts / font.name)
    args = ["-i", joined.name]
    graph, last = [], "[0:v]"
    for k, ins in enumerate(inserts, start=1):
        local = work / f"insert_{k}{ins.path.suffix.lower()}"
        shutil.copy2(ins.path, local)
        args += ["-i", local.name]
        graph.append(f"[{k}:v]scale={std.INSERT_MAX}:{std.INSERT_MAX}:force_original_aspect_ratio=decrease[i{k}]")
        graph.append(f"{last}[i{k}]overlay=(W-w)/2:{std.INSERT_CENTER_Y}-h/2:"
                     f"enable='between(t,{ins.start:.3f},{ins.end:.3f})'[v{k}]")
        last = f"[v{k}]"
    graph.append(f"{last}ass=subs.ass:fontsdir=fonts,format=yuv420p[vout]")
    graph.append(
        f"[0:a]{chain},loudnorm=I={std.LOUDNESS_LUFS}:TP=-1.5:LRA=11:"
        f"measured_I={loud['input_i']}:measured_TP={loud['input_tp']}:measured_LRA={loud['input_lra']}:"
        f"measured_thresh={loud['input_thresh']}:offset={loud['target_offset']}:linear=true,"
        f"aresample=48000[aout]"
    )
    args += ["-filter_complex", ";".join(graph), "-map", "[vout]", "-map", "[aout]",
             "-c:v", "libx264", "-profile:v", "high", "-preset", settings.video_preset, "-crf", "20",
             "-r", str(std.FPS), "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
             "-movflags", "+faststart", out_name]
    ffmpeg(*args, cwd=work)
    return work / out_name


# ---------- measuring the result (phiếu đo) ----------

def probe_output(path: Path) -> dict:
    proc = _run([find_ffmpeg_binary("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    data = json.loads(proc.stdout)
    v = next(s for s in data["streams"] if s["codec_type"] == "video")
    a = next((s for s in data["streams"] if s["codec_type"] == "audio"), {})
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    return {
        "width": int(v["width"]),
        "height": int(v["height"]),
        "fps": round(int(num) / int(den), 2) if int(den) else 0,
        "video_codec": v.get("codec_name"),
        "audio_codec": a.get("codec_name"),
        "audio_rate": int(a.get("sample_rate", 0) or 0),
        "duration_sec": round(float(data["format"]["duration"]), 2),
        "size_bytes": int(data["format"]["size"]),
    }


def measure_loudness(path: Path) -> dict:
    proc = ffmpeg("-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-")
    summary = proc.stderr[proc.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
    return {
        "loudness_lufs": float(i.group(1)) if i else None,
        "true_peak_db": float(peak.group(1)) if peak and peak.group(1) != "-inf" else None,
    }


def inner_silences(path: Path, duration: float, min_sec: float = std.SILENCE_CHECK_SEC) -> list[tuple[float, float]]:
    """Pauses of min_sec or more, not counting the very start and end."""
    proc = ffmpeg("-i", str(path), "-vn", "-af", f"silencedetect=noise=-35dB:d={min_sec}", "-f", "null", "-")
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", proc.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", proc.stderr)]
    out = []
    for k, s in enumerate(starts):
        e = ends[k] if k < len(ends) else duration
        if s > 0.3 and e < duration - 0.3:
            out.append((round(s, 2), round(e, 2)))
    return out


def noise_margin(path: Path, chain: str | None = None) -> float | None:
    """Speech level above the noise floor, in dB (bigger = cleaner)."""
    af = (chain + "," if chain else "") + "astats=measure_overall=RMS_level+Noise_floor:measure_perchannel=none"
    proc = ffmpeg("-i", str(path), "-vn", "-af", af, "-f", "null", "-")
    rms = re.findall(r"RMS level dB:\s*(-?[\d.]+|-inf)", proc.stderr)
    floor = re.findall(r"Noise floor dB:\s*(-?[\d.]+|-inf)", proc.stderr)
    if not rms or not floor or "inf" in rms[-1]:
        return None
    if "inf" in floor[-1]:
        return 120.0
    return round(float(rms[-1]) - float(floor[-1]), 1)
