"""Agent C: edit one folder of the Director's footage into a video waiting for approval (ADR-0012).

Rules held by code, not by prompts:
- only an APPROVED script whose hash still matches can be used, and subtitles come from it;
- footage is read only, and its hashes are compared before and after;
- the result goes to the Approval Engine as IN_REVIEW; nothing here can approve it;
- the copy into VIDEO/Hoàn thành/ happens only after the Director's APPROVED decision.
"""
import hashlib
import json
import shutil
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    AgentRun,
    ApprovalRequest,
    ApprovalStatus,
    AssetVersion,
    Department,
    Task,
    User,
    UserRole,
    VideoEditRun,
)
from app.qc.rules import disclaimer
from app.services import script_service
from app.services.approval_engine import create_asset_version_draft
from app.services.artifact_integrity import read_sealed_artifact
from app.services.audit_service import record_audit_log
from app.services.storage_service import upload_media_artifact
from app.video import align, render
from app.video import standard as std
from app.video.speech import Recognizer

AGENT_CODE = "video_editor"
SCOPE = "short_video_vertical"
SOURCE_DIR = "Video gốc"
DONE_DIR = "Hoàn thành"


class VideoEditError(Exception):
    """Editing cannot go on; the message is for the Director, in Vietnamese."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def source_folder(folder_no: str) -> Path:
    if not folder_no.isdigit():
        raise VideoEditError("Số thư mục chỉ gồm chữ số, ví dụ 1.")
    return Path(settings.video_root) / SOURCE_DIR / folder_no


def done_folder(folder_no: str) -> Path:
    return Path(settings.video_root) / DONE_DIR / folder_no


def approved_script(db: Session, day: str) -> tuple[dict, str]:
    """The script for that day, only if the Director approved exactly this version."""
    if not script_service.is_day(day):
        raise VideoEditError("Ngày kịch bản phải có dạng 2026-12-14.")
    item = script_service.find_item(script_service.load_plan(day[:7]), day)
    if item is None or not item.get("script", {}).get("lines"):
        raise VideoEditError(f"Chưa có kịch bản ngày {day}.")
    sha = script_service.script_hash(item)
    review = script_service.latest_review(db, day, sha)
    if review is None or review.status != script_service.APPROVED:
        raise VideoEditError(
            f"Kịch bản ngày {day} chưa được duyệt, hoặc đã bị sửa sau khi duyệt. Duyệt kịch bản trước khi dựng."
        )
    return item, sha


def hash_sources(folder: Path) -> dict[str, str]:
    out = {}
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            h = hashlib.sha256()
            with p.open("rb") as f:  # read only
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            out[p.relative_to(folder).as_posix()] = h.hexdigest()
    return out


def _task_for(db: Session, folder_no: str, day: str, title: str, actor: User) -> tuple[Task, VideoEditRun | None]:
    """Same folder and script → same task, so a new edit supersedes the previous version."""
    previous = db.scalar(
        select(VideoEditRun)
        .where(VideoEditRun.folder_no == folder_no, VideoEditRun.script_date == day)
        .order_by(VideoEditRun.created_at.desc())
        .limit(1)
    )
    if previous is not None:
        return db.get(Task, previous.task_id), previous
    dept = db.scalar(select(Department).where(Department.code == "MEDIA"))
    if dept is None:
        raise VideoEditError("Chưa có phòng MEDIA trong cơ sở dữ liệu. Chạy: python -m app.db.seed")
    task = Task(
        title=f"Video {folder_no} — {title}"[:255],
        description=f"Dựng từ VIDEO/{SOURCE_DIR}/{folder_no} theo kịch bản ngày {day} (Agent C).",
        department_id=dept.id,
        target_scope=SCOPE,
        created_by_id=actor.id,
        assigned_agent_code=AGENT_CODE,
    )
    db.add(task)
    db.commit()
    return task, None


def _record(db: Session, **fields) -> VideoEditRun:
    run = VideoEditRun(**fields)
    db.add(run)
    db.commit()
    return run


def _overlays(lines, takes, words, duration: float, title: str) -> list[render.Overlay]:
    by_line: dict[int, list[align.TimedWord]] = {}
    for w in words:
        by_line.setdefault(w.line, []).append(w)
    overlays: list[render.Overlay] = []
    for line in lines:
        ws = by_line.get(line.index)
        if not ws:
            continue
        big, note = align.parse_show(line.show)
        start, end = ws[0].start, ws[-1].end
        if big:
            length = min(max(end - start, std.BIG_TEXT_SEC[0]), std.BIG_TEXT_SEC[1])
            overlays.append(render.Overlay("BIG", big, start, start + length))
        if note:
            overlays.append(render.Overlay("NOTE", note, start, end))
    # Standard 7: big text must be on screen within the first 3 seconds.
    if not any(o.kind == "BIG" and o.start <= 3.0 for o in overlays):
        overlays.insert(0, render.Overlay("BIG", title, 0.0, min(std.BIG_TEXT_SEC[1], duration)))
    bigs = sorted((o for o in overlays if o.kind == "BIG"), key=lambda o: o.start)
    for a, b in zip(bigs, bigs[1:]):
        a.end = min(a.end, b.start)
    # Standard 1.1, section 10: the end-of-video notice from the handbook, always, the last 4 seconds.
    notice = disclaimer()
    if notice:
        overlays.append(render.Overlay("LEGAL", notice, max(duration - std.LEGAL_SEC, 0.0), duration))
    return overlays


def _inserts(folder: Path, words) -> list[render.Insert]:
    pictures = render.list_inserts(folder)
    out = []
    for line_no, path in pictures.items():
        ws = [w for w in words if w.line == line_no]
        if ws:
            out.append(render.Insert(path, ws[0].start, min(ws[-1].end, ws[0].start + std.BIG_TEXT_SEC[1])))
    return out


def _metrics(segments, cues, overlays, inserts, out_info, loudness, silences, takes, lines,
             ratio, noise_before, noise_after, cut_sec, overrides: std.Overrides) -> dict:
    duration = out_info["duration_sec"]
    minutes = duration / 60 if duration else 1
    shots = len(segments)
    return {
        **out_info,
        **loudness,
        "standard_version": std.STANDARD_VERSION,
        "shots": shots,
        "avg_shot_sec": round(duration / shots, 2) if shots else 0,
        "cuts_per_min": round(max(shots - 1, 0) / minutes, 2),
        "removed_sec": round(cut_sec, 2),
        "big_text_per_min": round(sum(1 for o in overlays if o.kind == "BIG") / minutes, 2),
        "inserts_per_min": round(len(inserts) / minutes, 2),
        "subtitle_cues": len(cues),
        "subtitle_size": overrides.sub_size,
        "subtitle_bottom_px": overrides.sub_bottom,
        "subtitle_color": std.SUB_COLOR,
        "highlight_color": std.HIGHLIGHT_COLOR,
        "zoom": overrides.zoom,
        "denoise": overrides.denoise,
        "inner_silences_over_0_8s": len(silences),
        "speech_match_ratio": round(ratio, 3),
        "lines_total": len(lines),
        "lines_kept": len(takes),
        "noise_margin_before_db": noise_before,
        "noise_margin_after_db": noise_after,
        "noise_gain_db": round(noise_after - noise_before, 1) if noise_before is not None and noise_after is not None else None,
    }


def edit_video(
    db: Session,
    *,
    folder_no: str,
    script_date: str,
    actor: User,
    recognizer: Recognizer | None = None,
    overrides: dict | None = None,
    revision_note: str = "",
    qc_recognizer: Recognizer | None = None,
    qc_reader=None,
) -> VideoEditRun:
    """Edit VIDEO/Video gốc/<folder_no> with the approved script of script_date, then hand it to Agent D.

    Agent C no longer submits for review itself (ADR-0013): it leaves a draft, and Agent D checks it
    and sends it to the Director, or returns it with a report.
    """
    if actor.role not in (UserRole.AGENT_SERVICE.value, UserRole.HUMAN_DIRECTOR.value):
        raise VideoEditError("Chỉ Agent dựng video hoặc Director được chạy dựng video.")
    if recognizer is None:
        from app.video.speech import recognize as recognizer
    opts = std.Overrides.from_dict(overrides)
    folder = source_folder(folder_no)
    if not folder.is_dir():
        raise VideoEditError(f"Không có thư mục VIDEO/{SOURCE_DIR}/{folder_no}.")
    clip_paths = render.list_clips(folder)
    if not clip_paths:
        raise VideoEditError(f"Thư mục VIDEO/{SOURCE_DIR}/{folder_no} chưa có đoạn quay nào (.mp4, .mov).")
    item, script_sha = approved_script(db, script_date)

    before = hash_sources(folder)
    task, previous = _task_for(db, folder_no, script_date, item.get("title", ""), actor)
    agent_run = AgentRun(agent_code=AGENT_CODE, task_id=task.id, status="RUNNING", model_used="faster-whisper+ffmpeg")
    db.add(agent_run)
    db.commit()

    base = dict(folder_no=folder_no, task_id=task.id, script_date=script_date, script_sha256=script_sha,
                standard_version=std.STANDARD_VERSION, source_files=json.dumps(before),
                overrides=json.dumps(opts.to_dict()), revision_note=revision_note, created_by_id=actor.id)
    warnings: list[str] = []
    work = Path(settings.video_work_dir) / f"{folder_no}-{uuid.uuid4().hex[:8]}"
    work.mkdir(parents=True, exist_ok=True)

    def fail(message: str, **extra) -> VideoEditError:
        agent_run.status = "FAILED"
        agent_run.output_summary = message
        agent_run.finished_at = _now()
        _record(db, status="FAILED", warnings=json.dumps(warnings + [message], ensure_ascii=False), **base, **extra)
        return VideoEditError(message)

    try:
        clips = [render.probe(p) for p in clip_paths]
        for c in clips:
            if c.landscape:
                warnings.append(f"{c.path.name} quay ngang: đã cắt giữa thành dọc.")
            if not c.has_audio:
                warnings.append(f"{c.path.name} không có tiếng.")

        heard_words: list[align.HeardWord] = []
        for i, c in enumerate(clips):
            if not c.has_audio:
                continue
            wav = work / f"speech_{i:02d}.wav"
            render.extract_speech_audio(c.path, wav)
            heard_words += recognizer(wav, i)
        heard = align.heard_tokens(heard_words)

        lines = align.script_lines(item)
        takes = align.choose_takes(lines, heard)
        ratio = align.match_ratio(lines, takes)
        missing = [l.index for l in lines if l.index not in takes]
        if missing:
            warnings.append("Không tìm thấy câu kịch bản số: " + ", ".join(map(str, missing)) + ".")
        weak = [n for n, t in takes.items() if t.coverage < std.MATCH_OK]
        if weak:
            warnings.append("Câu nói lệch kịch bản (phụ đề vẫn theo kịch bản): " + ", ".join(map(str, sorted(weak))) + ".")
        if ratio < std.MATCH_MIN:
            raise fail(f"Lời nói chỉ khớp {ratio:.0%} kịch bản (cần ít nhất {std.MATCH_MIN:.0%}). Không dựng.")

        drop = []
        if opts.drop_ranges and previous is not None:
            prev_segments = [align.Segment(**s) for s in json.loads(previous.edit_list).get("segments", [])]
            drop = align.drop_ranges_to_source(prev_segments, opts.drop_ranges)
        segments = align.plan_segments(takes, heard, [c.duration for c in clips], opts.kept_pause_sec, drop)
        planned = sum(s.length for s in segments)
        if planned <= std.MIN_DURATION_SEC:
            raise fail(f"Sau khi cắt chỉ còn {planned:.1f} giây; video ngắn phải dài trên 60 giây.")

        words = align.timed_script_words(lines, takes, heard, segments)
        cues = align.build_cues(words)
        overlays = _overlays(lines, takes, words, planned, item.get("title", ""))
        inserts = _inserts(folder, words)

        joined = render.cut_segments(clips, segments, work, opts.zoom)
        chain = render.voice_chain(opts.denoise)
        loud = render.measure_loudnorm(joined, chain)
        render.write_ass(work / "subs.ass", cues, overlays, opts.sub_size, opts.sub_bottom)
        out_name = f"video_{folder_no}.mp4"
        output = render.final_render(joined, work, inserts, chain, loud, out_name)

        info = render.probe_output(output)
        loudness = render.measure_loudness(output)
        silences = render.inner_silences(output, info["duration_sec"])
        noise_before = render.noise_margin(joined)
        noise_after = render.noise_margin(output)
        cut_sec = sum(c.duration for c in clips) - planned
        metrics = _metrics(segments, cues, overlays, inserts, info, loudness, silences, takes, lines,
                           ratio, noise_before, noise_after, cut_sec, opts)
        metrics["retakes_dropped"] = sum(
            max(len(align._candidates(l, heard)) - 1, 0) for l in lines  # noqa: SLF001
        )

        after = hash_sources(folder)
        if after != before:
            raise fail("Tệp trong thư mục cảnh gốc đã thay đổi trong lúc dựng. Dừng lại, không gửi duyệt.")

        problems = []
        if (info["width"], info["height"]) != (std.WIDTH, std.HEIGHT):
            problems.append(f"khung {info['width']}x{info['height']}")
        if info["duration_sec"] <= std.MIN_DURATION_SEC:
            problems.append(f"chỉ dài {info['duration_sec']} giây")
        if problems:
            raise fail("Tự đo không đạt: " + "; ".join(problems) + ".")
        if loudness["loudness_lufs"] is None or abs(loudness["loudness_lufs"] - std.LOUDNESS_LUFS) > std.LOUDNESS_TOLERANCE:
            warnings.append(f"Độ to {loudness['loudness_lufs']} LUFS, lệch chuẩn −14.")
        if loudness["true_peak_db"] is not None and loudness["true_peak_db"] > std.TRUE_PEAK_DB:
            warnings.append(f"Đỉnh tiếng {loudness['true_peak_db']} dB, vượt −1.")
        if silences:
            warnings.append(f"Còn {len(silences)} khoảng lặng dài hơn 0,8 giây.")
        if not std.TARGET_DURATION_SEC[0] <= info["duration_sec"] <= std.TARGET_DURATION_SEC[1]:
            warnings.append(f"Dài {info['duration_sec']} giây, ngoài khoảng mục tiêu 75–95 giây.")
        if info["duration_sec"] > std.MAX_DURATION_SEC:
            warnings.append("Dài hơn 3 phút.")

        edit_list = {
            "clips": [c.path.name for c in clips],
            "segments": [asdict(s) for s in segments],
            "takes": {str(n): {"first": t.first, "last": t.last, "coverage": round(t.coverage, 3)} for n, t in takes.items()},
            "cues": [{"start": round(c.start, 3), "end": round(c.end, 3), "text": c.text} for c in cues],
            "overlays": [asdict(o) for o in overlays],
            "inserts": [{"file": i.path.name, "start": i.start, "end": i.end} for i in inserts],
            "voice_chain": chain,
        }

        key_base = f"media/{task.id}/{uuid.uuid4().hex[:8]}_video_{folder_no}"
        uri = upload_media_artifact(output, f"{key_base}.mp4", "video/mp4")
        sidecar = work / "edit.json"
        sidecar.write_text(json.dumps({"edit_list": edit_list, "metrics": metrics, "warnings": warnings},
                                      ensure_ascii=False, indent=1), encoding="utf-8")
        upload_media_artifact(sidecar, f"{key_base}.json", "application/json")

        summary = (f"Video {folder_no} dựng từ {len(clips)} đoạn quay, kịch bản {script_date}; "
                   f"dài {info['duration_sec']} giây; lời khớp {ratio:.0%}"
                   + (f"; {len(warnings)} cảnh báo" if warnings else ""))
        asset, _req = create_asset_version_draft(db, task=task, approval_scope=SCOPE, artifact_uri=uri,
                                                 summary=summary, actor=actor)
        run = _record(db, status="SUBMITTED", asset_version_id=asset.id,
                      edit_list=json.dumps(edit_list, ensure_ascii=False),
                      metrics=json.dumps(metrics, ensure_ascii=False),
                      warnings=json.dumps(warnings, ensure_ascii=False), **base)
        agent_run.status = "SUCCEEDED"
        agent_run.output_summary = summary + "; chuyển Agent Kiểm duyệt"
        agent_run.finished_at = _now()
        db.commit()
    except VideoEditError:
        raise
    except Exception as exc:  # noqa: BLE001 — record every failure before reporting it
        db.rollback()
        raise fail(f"Lỗi khi dựng: {exc}") from exc
    finally:
        shutil.rmtree(work, ignore_errors=True)

    # Agent D checks the draft; a failing check never undoes the edit, it leaves a report.
    from app.qc.service import check_version  # noqa: PLC0415 — Agent D imports this module too
    check_version(db, asset.id, recognizer=qc_recognizer, reader=qc_reader)
    db.refresh(run)
    return run


def _notify(title: str, version_id: str) -> None:
    from app.services.telegram_service import notify_waiting_approval

    notify_waiting_approval(title, version_id)


def deliver_if_approved(db: Session, request_id: str, actor: User) -> Path | None:
    """After the Director's APPROVED decision: put the sealed file in VIDEO/Hoàn thành/<số>/.

    Checks everything again itself, so calling it early, or as someone else, does nothing.
    Never overwrites a file that is already there.
    """
    req = db.get(ApprovalRequest, request_id)
    if req is None:
        return None
    run = db.scalar(select(VideoEditRun).where(VideoEditRun.asset_version_id == req.asset_version_id,
                                               VideoEditRun.status == "SUBMITTED"))
    if run is None:
        return None
    if actor.role != UserRole.HUMAN_DIRECTOR.value or req.approval_status != ApprovalStatus.APPROVED.value:
        record_audit_log(db, actor_id=actor.id, actor_role=actor.role, action="VIDEO_DELIVERY_BLOCKED",
                         resource_type="approval_request", resource_id=req.id,
                         detail=f"status={req.approval_status}")
        db.commit()
        return None
    asset = db.get(AssetVersion, req.asset_version_id)
    data = read_sealed_artifact(db, asset, actor)
    target_dir = done_folder(run.folder_no)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"video_{run.folder_no}_{asset.version_id}.mp4"
    try:
        with target.open("xb") as f:
            f.write(data)
    except FileExistsError:
        return target
    record_audit_log(db, actor_id=actor.id, actor_role=actor.role, action="VIDEO_DELIVERED",
                     resource_type="asset_version", resource_id=asset.version_id,
                     detail=f"VIDEO/{DONE_DIR}/{run.folder_no}/{target.name}")
    db.commit()
    return target
