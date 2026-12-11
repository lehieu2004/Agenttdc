import json
import os
import shutil
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

from app.core.config import settings

SCOPE_SPECS: dict[str, dict[str, object]] = {
    "short_video_vertical": {
        "width": 1080,
        "height": 1920,
        "ext": "mp4",
        "content_type": "video/mp4",
        "duration_sec": 3,
        "label": "SHORT VIDEO (9:16)",
    },
    "long_video_landscape": {
        "width": 1920,
        "height": 1080,
        "ext": "mp4",
        "content_type": "video/mp4",
        "duration_sec": 4,
        "label": "LONG VIDEO (16:9)",
    },
    "image_poster_thumb": {
        "width": 1280,
        "height": 720,
        "ext": "png",
        "content_type": "image/png",
        "duration_sec": 0,
        "label": "IMAGE / THUMBNAIL (16:9)",
    },
}


@dataclass
class ProducedMediaResult:
    """Output metadata from running the Media Production Pipeline."""

    local_path: Path
    object_key: str
    content_type: str
    summary: str
    qc_report: dict[str, object]
    model_used: str


def find_ffmpeg_binary(name: str = "ffmpeg") -> str:
    """Locate ffmpeg or ffprobe on PATH or in WinGet Gyan.FFmpeg package directory."""
    found = shutil.which(name)
    if found:
        return found

    local_appdata = os.environ.get("LOCALAPPDATA", "")
    if local_appdata:
        pkg_root = Path(local_appdata) / "Microsoft" / "WinGet" / "Packages"
        for candidate in pkg_root.glob(f"Gyan.FFmpeg*/**/{name}.exe"):
            return str(candidate)

    raise RuntimeError(f"Required binary '{name}' not found on PATH or WinGet packages")


def _parse_json_object(raw_text: str) -> dict[str, object]:
    """Extract and parse a JSON object, stripping optional markdown code fences."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object from AI response")
    return parsed


def generate_production_plan(
    title: str, description: str, target_scope: str
) -> tuple[dict[str, object], str]:
    """Generate structured Brief, Script, and Storyboard using Claude API (primary)."""
    prompt = (
        f"Bạn là Media Strategist của TDC AI Enterprise. Hãy lập kế hoạch sản xuất ngắn gọn bằng JSON "
        f"với các khóa: brief, hook, script (mảng gồm scene, visual, vo) cho sản phẩm '{title}' "
        f"(mô tả: '{description}', định dạng: '{target_scope}'). Chỉ trả về JSON hợp lệ."
    )

    if settings.anthropic_api_key:
        try:
            resp = httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": settings.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": settings.anthropic_model,
                    "max_tokens": 800,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=25.0,
            )
            resp.raise_for_status()
            text = resp.json()["content"][0]["text"]
            parsed = _parse_json_object(text)
            if "brief" in parsed:
                parsed["target_scope"] = target_scope
                return parsed, settings.anthropic_model
        except Exception:
            pass

    if settings.gemini_api_key:
        try:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.5-flash:generateContent?key={settings.gemini_api_key}"
            )
            resp = httpx.post(
                url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _parse_json_object(text)
            if "brief" in parsed:
                parsed["target_scope"] = target_scope
                return parsed, "gemini-2.5-flash"
        except Exception:
            pass

    return (
        {
            "brief": f"Sản phẩm {target_scope} cho chủ đề: {title}",
            "hook": description or f"Khám phá {title} cùng TDC",
            "script": [
                {"scene": 1, "visual": "Title card & brand intro", "vo": f"Giới thiệu {title}"},
                {"scene": 2, "visual": "Key message & CTA", "vo": description or "TDC AI Enterprise"},
            ],
            "target_scope": target_scope,
        },
        "deterministic-local",
    )


def _render_card_image(
    output_png: Path,
    *,
    width: int,
    height: int,
    title: str,
    subtitle: str,
    scope_label: str,
) -> None:
    """Render a clean branded frame/poster image using Pillow."""
    img = Image.new("RGB", (width, height), color=(11, 15, 25))
    draw = ImageDraw.Draw(img)

    # Accent border & header bar
    draw.rectangle([24, 24, width - 24, height - 24], outline=(56, 189, 248), width=4)
    draw.rectangle([48, 48, width - 48, 130], fill=(17, 24, 39))

    font_lg = ImageFont.load_default(size=max(28, width // 28))
    font_md = ImageFont.load_default(size=max(20, width // 42))

    draw.text((72, 72), f"TDC AI ENTERPRISE | {scope_label}", fill=(56, 189, 248), font=font_md)
    draw.text((72, height // 2 - 40), title[:60], fill=(248, 250, 252), font=font_lg)
    draw.text((72, height // 2 + 30), subtitle[:90], fill=(148, 163, 184), font=font_md)
    img.save(output_png, format="PNG")


def run_technical_qc(file_path: Path, target_scope: str) -> dict[str, object]:
    """Run AI Controller technical QC using ffprobe to verify dimensions and codec."""
    spec = SCOPE_SPECS[target_scope]
    if not file_path.exists() or file_path.stat().st_size == 0:
        raise RuntimeError("QC failed: output file missing or empty")

    ffprobe = find_ffmpeg_binary("ffprobe")
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,codec_name",
        "-of",
        "json",
        str(file_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    probe_data = json.loads(proc.stdout)
    streams = probe_data.get("streams", [])
    if not streams:
        raise RuntimeError("QC failed: no video/image stream found")

    stream = streams[0]
    expected_w, expected_h = int(spec["width"]), int(spec["height"])
    actual_w, actual_h = int(stream["width"]), int(stream["height"])
    if (actual_w, actual_h) != (expected_w, expected_h):
        raise RuntimeError(
            f"QC failed: expected {expected_w}x{expected_h}, got {actual_w}x{actual_h}"
        )

    return {
        "qc_passed": True,
        "width": actual_w,
        "height": actual_h,
        "codec": stream.get("codec_name"),
        "size_bytes": file_path.stat().st_size,
    }


def produce_media_asset(
    *,
    task_id: str,
    title: str,
    description: str,
    target_scope: str,
) -> ProducedMediaResult:
    """Execute Brief -> Render (Pillow + FFmpeg) -> Technical QC for a media task."""
    if target_scope not in SCOPE_SPECS:
        raise ValueError(f"Unsupported media scope '{target_scope}'")

    spec = SCOPE_SPECS[target_scope]
    width = int(spec["width"])
    height = int(spec["height"])
    ext = str(spec["ext"])
    content_type = str(spec["content_type"])
    plan, model_used = generate_production_plan(title, description, target_scope)

    work_dir = Path(tempfile.mkdtemp(prefix="tdc_media_"))
    card_png = work_dir / "frame.png"
    _render_card_image(
        card_png,
        width=width,
        height=height,
        title=title,
        subtitle=str(plan["hook"]),
        scope_label=str(spec["label"]),
    )

    output_file = work_dir / f"{task_id[:8]}_{target_scope}.{ext}"
    if ext == "png":
        shutil.copy2(card_png, output_file)
    else:
        ffmpeg = find_ffmpeg_binary("ffmpeg")
        duration_sec = str(spec["duration_sec"])
        cmd = [
            ffmpeg,
            "-y",
            "-loop",
            "1",
            "-i",
            str(card_png),
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-c:v",
            "libx264",
            "-t",
            duration_sec,
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(output_file),
        ]
        subprocess.run(cmd, capture_output=True, text=True, check=True)

    qc_report = run_technical_qc(output_file, target_scope)
    object_key = f"media/{task_id}/{uuid.uuid4().hex}/{output_file.name}"
    summary = json.dumps({"plan": plan, "qc": qc_report, "model": model_used}, ensure_ascii=False)

    return ProducedMediaResult(
        local_path=output_file,
        object_key=object_key,
        content_type=content_type,
        summary=summary,
        qc_report=qc_report,
        model_used=model_used,
    )
