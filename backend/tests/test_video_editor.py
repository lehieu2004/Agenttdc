"""Agent C, video editor (ADR-0012): script-true subtitles, cutting, approval gates, footage untouched."""
import json
import subprocess
from pathlib import Path

import pytest

from app.core.config import settings
from app.db.models import AppendOnlyError, ApprovalRequest, ScriptReview, User, VideoEditRun
from app.services import script_service
from app.services.media_pipeline import find_ffmpeg_binary
from app.video import align, render
from app.video import standard as std
from app.video.service import VideoEditError, deliver_if_approved, edit_video, hash_sources
from app.video.vntext import highlight_flags, normalize_word, read_number

DAY = "2026-12-14"


# ---------- Vietnamese text ----------

@pytest.mark.parametrize("text,words", [
    ("10", "mười"),
    ("15", "mười lăm"),
    ("21", "hai mươi mốt"),
    ("105", "một trăm linh năm"),
    ("1.000", "một nghìn"),
    ("2,5", "hai phẩy năm"),
    ("1.250.000", "một triệu hai trăm năm mươi nghìn"),
])
def test_numbers_are_read_in_vietnamese(text, words):
    assert " ".join(read_number(text)) == words


def test_heard_and_written_forms_meet():
    assert normalize_word("10%") == normalize_word("mười") + ["phần", "trăm"]
    assert normalize_word("Mười") == ["mười"]
    assert normalize_word("lăm") == normalize_word("năm")
    assert normalize_word("ngàn,") == ["nghìn"]
    assert normalize_word("—") == []


def test_numbers_are_highlighted_but_not_a_lone_one():
    words = "Giảm giá mười phần trăm, một món lãi 20 nghìn".split()
    flags = dict(zip(words, highlight_flags(words)))
    assert flags["mười"] and flags["phần"] and flags["trăm,"] and flags["20"]
    assert not flags["một"] and not flags["món"] and not flags["Giảm"]


# ---------- matching speech to the script ----------

def _item(lines: list[str], shows: list[str] | None = None) -> dict:
    shows = shows or [""] * len(lines)
    return {"date": DAY, "title": "Giảm giá 10%", "status": "ready",
            "script": {"lines": [{"say": s, "show": sh} for s, sh in zip(lines, shows)]}}


def _say(text: str, clip: int, t0: float, step: float = 0.4) -> tuple[list[align.HeardWord], float]:
    out = []
    for w in text.split():
        out.append(align.HeardWord(w.strip(",.?!"), clip, t0, t0 + step - 0.05))
        t0 += step
    return out, t0


def test_last_complete_take_of_a_line_is_kept():
    item = _item(["Một hai ba bốn năm sáu.", "Bảy tám chín mười mười một.", "Xin chào các bạn nhé."])
    w1, t = _say("Một hai ba bốn năm sáu", 0, 0.5)
    w2a, t = _say("Bảy tám chín", 0, t + 1.0)  # stumbled, stopped
    w2b, t = _say("Bảy tám chín mười mười một", 0, t + 1.5)
    w3, t = _say("Xin chào các bạn nhé", 0, t + 0.3)
    heard = align.heard_tokens(w1 + w2a + w2b + w3)
    lines = align.script_lines(item)
    takes = align.choose_takes(lines, heard)
    assert set(takes) == {1, 2, 3}
    assert heard[takes[2].first].start == pytest.approx(w2b[0].start)
    assert align.match_ratio(lines, takes) == pytest.approx(1.0)

    segments = align.plan_segments(takes, heard, [t + 1])
    kept = [(s.start, s.end) for s in segments]
    assert not any(s <= w2a[0].start <= e for s, e in kept), "the stumbled take must be cut"
    out_len = sum(s.length for s in segments)
    assert out_len < t - 2.5  # the 1 s and 1.5 s pauses and the bad take are gone


def test_long_pauses_are_shortened_and_timeline_is_continuous():
    item = _item(["một hai ba bốn"])
    words = [align.HeardWord("một", 0, 1.0, 1.3), align.HeardWord("hai", 0, 1.4, 1.7),
             align.HeardWord("ba", 0, 3.7, 4.0), align.HeardWord("bốn", 0, 4.1, 4.4)]
    heard = align.heard_tokens(words)
    lines = align.script_lines(item)
    segments = align.plan_segments(align.choose_takes(lines, heard), heard, [6.0], kept_pause=0.25)
    assert len(segments) == 2
    assert segments[0].end == pytest.approx(1.7 + 0.125)
    assert segments[1].start == pytest.approx(3.7 - 0.125)
    assert segments[1].out_start == pytest.approx(segments[0].length)


def test_subtitles_are_the_script_words_exactly():
    say = ["Giảm giá mười phần trăm, bạn phải bán thêm bao nhiêu để lợi nhuận vẫn như cũ?",
           "Nếu bạn nghĩ là mười phần trăm, thì bạn đang tính thiếu rất nhiều."]
    item = _item(say)
    heard_words, t = _say("Giảm giá 10% bạn phải bán thêm bao nhiêu để lợi nhuận vẫn như cũ", 0, 0.3)
    more, t = _say("nếu bạn nghĩ là mười phần trăm thì bạn đang tính thiếu nhiều", 0, t + 0.2)  # skipped 'rất'
    heard = align.heard_tokens(heard_words + more)
    lines = align.script_lines(item)
    takes = align.choose_takes(lines, heard)
    segments = align.plan_segments(takes, heard, [t + 1])
    words = align.timed_script_words(lines, takes, heard, segments)
    cues = align.build_cues(words)
    assert " ".join(c.text for c in cues) == " ".join(say)
    for c in cues:
        assert len(c.rows) <= std.SUB_MAX_LINES
        assert all(len(" ".join(w.text for w in r)) <= std.SUB_MAX_CHARS for r in c.rows)
        assert c.end - c.start >= std.SUB_MIN_SEC - 1e-6
    starts = [c.start for c in cues]
    assert starts == sorted(starts)
    assert any(w.highlight for w in words if w.text.startswith("mười"))


def test_big_text_and_note_come_from_the_show_column():
    assert align.parse_show("Nhìn thẳng máy quay. Chữ lớn: GIẢM GIÁ 10% → BÁN THÊM BAO NHIÊU?") == (
        "GIẢM GIÁ 10% → BÁN THÊM BAO NHIÊU?", None)
    assert align.parse_show("Hình món hàng: GIÁ 100 – VỐN 80 = LÃI 20. Ghi chữ: ví dụ minh họa") == (
        "GIÁ 100 – VỐN 80 = LÃI 20", "ví dụ minh họa")
    assert align.parse_show("Nhìn thẳng máy quay, nói chậm.") == (None, None)


def test_quick_fixes_are_checked():
    assert std.Overrides.from_dict({"sub_size": 72}).sub_size == 72
    with pytest.raises(ValueError):
        std.Overrides.from_dict({"sub_size": 300})
    with pytest.raises(ValueError):
        std.Overrides.from_dict({"pitch": 2})  # no way to change the voice
    with pytest.raises(ValueError):
        std.Overrides.from_dict({"denoise": "ai"})


def test_drop_ranges_map_back_to_footage():
    segs = [align.Segment(0, 2.0, 5.0, 0.0), align.Segment(1, 1.0, 4.0, 3.0)]
    assert align.drop_ranges_to_source(segs, [(2.5, 4.0)]) == [(0, 4.5, 5.0), (1, 1.0, 2.0)]


def test_voice_cleaning_never_changes_pitch_or_speed():
    for level in std.DENOISE_LEVELS:
        chain = render.voice_chain(level)
        for forbidden in ("asetrate", "atempo", "rubberband", "pitch"):
            assert forbidden not in chain
    assert "afftdn" not in render.voice_chain("tat")
    assert "afftdn=nr=12" in render.voice_chain("vua")


# ---------- the whole edit, with real FFmpeg and a stand-in recognizer ----------

LINES = [
    "Giảm giá mười phần trăm, bạn phải bán thêm bao nhiêu để lợi nhuận vẫn như cũ? Nếu bạn nghĩ là "
    "mười phần trăm, thì bạn đang tính thiếu rất nhiều, và đây là lý do mà nhiều chủ cửa hàng bị lỗ.",
    "Tôi ví dụ. Bạn bán một món hàng giá một trăm nghìn. Vốn tám mươi nghìn. Mỗi món, bạn lãi hai "
    "mươi nghìn đồng, nghe thì có vẻ ổn nhưng hãy xem chuyện gì xảy ra khi bạn giảm giá cho khách.",
    "Giờ bạn giảm mười phần trăm, còn chín mươi nghìn. Nhưng vốn vẫn là tám mươi nghìn, nhà cung cấp "
    "đâu có giảm cho bạn. Tiền lãi chỉ còn mười nghìn. Giá giảm một phần mười, mà lãi mất một nửa.",
    "Muốn kiếm lại đúng số tiền cũ, bạn phải bán gấp đôi. Trước bán một nghìn món, giờ phải bán hai "
    "nghìn món. Mà bán gấp đôi thì kho, xe, nhân viên cũng bận hơn, chi phí cũng tăng theo rất nhanh.",
    "Vậy trước khi giảm giá, hãy tính xem bạn còn lãi bao nhiêu trên mỗi món, rồi mới quyết định. Nếu "
    "biên lãi mỏng, đừng giảm giá, hãy tặng thêm dịch vụ hoặc quà nhỏ để giữ chân khách hàng của bạn.",
]
SHOWS = ["Nhìn thẳng máy quay. Chữ lớn: GIẢM GIÁ 10% → BÁN THÊM BAO NHIÊU?",
         "Hình món hàng: GIÁ 100 – VỐN 80 = LÃI 20. Ghi chữ: ví dụ minh họa",
         "Cột giá tụt nhẹ, cột lãi tụt một nửa: LÃI 20 → 10. Ghi chữ: ví dụ minh họa", "", ""]
STEP = 0.4


def _make_clip(path: Path, seconds: float) -> None:
    subprocess.run([find_ffmpeg_binary("ffmpeg"), "-hide_banner", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"testsrc=size=270x480:rate=30:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=220:sample_rate=48000:duration={seconds}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(path)],
                   check=True)


@pytest.fixture()
def studio(client_and_actors, tmp_path, monkeypatch):
    client, actors = client_and_actors
    video_root = tmp_path / "VIDEO"
    source = video_root / "Video gốc" / "1"
    (source / "chen").mkdir(parents=True)
    (video_root / "Hoàn thành" / "1").mkdir(parents=True)
    plan_dir = video_root / "Kế hoạch"
    plan_dir.mkdir()
    monkeypatch.setattr(settings, "video_root", str(video_root))
    monkeypatch.setattr(settings, "content_plan_dir", str(plan_dir))
    monkeypatch.setattr(settings, "video_work_dir", str(tmp_path / "work"))
    monkeypatch.setattr(settings, "video_preset", "ultrafast")

    item = _item(LINES, SHOWS)
    (plan_dir / "2026-12.json").write_text(json.dumps({"month": "2026-12", "items": [item]}, ensure_ascii=False),
                                           encoding="utf-8")
    db = actors["session_factory"]()
    db.add(ScriptReview(script_date=DAY, script_sha256=script_service.script_hash(item), status="APPROVED",
                        note="", channel="web", decided_by=actors["director_id"]))
    db.commit()

    # Clip 1 says lines 1-3 (with a stumble on line 2); clip 2 says lines 4-5.
    script: dict[int, list[align.HeardWord]] = {}
    w1, t = _say(LINES[0], 0, 0.5, STEP)
    bad, t = _say(" ".join(LINES[1].split()[:5]), 0, t + 1.2, STEP)
    w2, t = _say(LINES[1].replace("một trăm nghìn", "100 nghìn"), 0, t + 1.5, STEP)
    w3, t = _say(LINES[2], 0, t + 0.3, STEP)
    script[0] = w1 + bad + w2 + w3
    clip0_len = t + 1.0
    w4, t = _say(LINES[3], 1, 0.8, STEP)
    w5, t = _say(LINES[4], 1, t + 2.0, STEP)
    script[1] = w4 + w5
    clip1_len = t + 1.0
    _make_clip(source / "01.mp4", clip0_len)
    _make_clip(source / "02.mp4", clip1_len)
    subprocess.run([find_ffmpeg_binary("ffmpeg"), "-hide_banner", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=c=orange:size=400x300", "-frames:v", "1", str(source / "chen" / "02.png")],
                   check=True)

    def recognizer(_wav: Path, clip: int) -> list[align.HeardWord]:
        return list(script[clip])

    def qc_recognizer(_wav: Path, clip: int) -> list[align.HeardWord]:
        """Agent D hears the finished video (ADR-0013): every script word, once, in order."""
        words, _ = _say(" ".join(LINES), clip, 0.5, STEP)
        return words

    yield {"client": client, "actors": actors, "db": db, "source": source, "item": item,
           "recognizer": recognizer, "qc_recognizer": qc_recognizer,
           "done": video_root / "Hoàn thành" / "1", "plan_dir": plan_dir}
    db.close()


def _agent(s) -> User:
    return s["db"].get(User, s["actors"]["agent_id"])


def test_full_edit_waits_for_the_director_then_lands_in_finished(studio):
    s = studio
    before = hash_sources(s["source"])
    files_before = sorted(p.name for p in s["source"].rglob("*"))

    run = edit_video(s["db"], folder_no="1", script_date=DAY, actor=_agent(s), recognizer=s["recognizer"],
                     qc_recognizer=s["qc_recognizer"])

    assert run.status == "SUBMITTED"
    metrics = json.loads(run.metrics)
    assert (metrics["width"], metrics["height"], metrics["fps"]) == (1080, 1920, 30)
    assert metrics["video_codec"] == "h264" and metrics["audio_codec"] == "aac"
    assert metrics["duration_sec"] > 60
    assert metrics["speech_match_ratio"] >= 0.98
    assert abs(metrics["loudness_lufs"] - std.LOUDNESS_LUFS) <= std.LOUDNESS_TOLERANCE
    assert metrics["inner_silences_over_0_8s"] == 0
    assert metrics["standard_version"] == std.STANDARD_VERSION
    assert metrics["inserts_per_min"] > 0
    edit = json.loads(run.edit_list)
    assert " ".join(c["text"] for c in edit["cues"]) == " ".join(" ".join(LINES).split())
    first_big = min(o["start"] for o in edit["overlays"] if o["kind"] == "BIG")
    assert first_big <= 3.0
    assert any(o["text"] == "GIÁ 100 – VỐN 80 = LÃI 20" for o in edit["overlays"])

    # Footage untouched, nothing written next to it.
    assert hash_sources(s["source"]) == before
    assert sorted(p.name for p in s["source"].rglob("*")) == files_before

    # Waiting for the Director; the finished folder is still empty.
    req = s["db"].query(ApprovalRequest).filter_by(asset_version_id=run.asset_version_id).one()
    assert req.approval_status == "IN_REVIEW"
    assert list(s["done"].iterdir()) == []

    # Agent and technical admin cannot approve, and cannot push the file into "Hoàn thành".
    for who in ("agent_hdr", "admin_hdr"):
        r = s["client"].post(f"/api/approvals/{req.id}/decide", json={"decision": "APPROVED"},
                             headers=s["actors"][who])
        assert r.status_code == 403
    assert deliver_if_approved(s["db"], req.id, _agent(s)) is None
    assert list(s["done"].iterdir()) == []

    # The Director approves: the sealed file is copied once.
    r = s["client"].post(f"/api/approvals/{req.id}/decide", json={"decision": "APPROVED"},
                         headers=s["actors"]["director_hdr"])
    assert r.status_code == 200, r.text
    finished = list(s["done"].iterdir())
    assert len(finished) == 1 and finished[0].stat().st_size == metrics["size_bytes"]
    director = s["db"].get(User, s["actors"]["director_id"])
    s["db"].expire_all()
    assert deliver_if_approved(s["db"], req.id, director) == finished[0]  # no overwrite, no second copy
    assert len(list(s["done"].iterdir())) == 1

    # The run is kept forever.
    run = s["db"].get(VideoEditRun, run.id)
    run.status = "FAILED"
    with pytest.raises(AppendOnlyError):
        s["db"].commit()
    s["db"].rollback()


def test_unapproved_or_changed_script_is_refused(studio):
    s = studio
    item = dict(s["item"], title="Tiêu đề đã sửa sau khi duyệt")
    (s["plan_dir"] / "2026-12.json").write_text(json.dumps({"items": [item]}, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(VideoEditError, match="chưa được duyệt"):
        edit_video(s["db"], folder_no="1", script_date=DAY, actor=_agent(s), recognizer=s["recognizer"])
    with pytest.raises(VideoEditError, match="Chưa có kịch bản"):
        edit_video(s["db"], folder_no="1", script_date="2026-12-20", actor=_agent(s), recognizer=s["recognizer"])
    r = s["client"].post("/api/media/video-edit", json={"folder_no": "1", "script_date": DAY},
                         headers=s["actors"]["director_hdr"])
    assert r.status_code == 400


def test_speech_far_from_script_is_not_edited(studio):
    s = studio

    def wrong(_wav, clip):
        words, _ = _say("hôm nay trời đẹp quá chúng ta đi chơi thôi " * 20, clip, 0.5)
        return words

    with pytest.raises(VideoEditError, match="khớp"):
        edit_video(s["db"], folder_no="1", script_date=DAY, actor=_agent(s), recognizer=wrong)
    runs = s["db"].query(VideoEditRun).all()
    assert [r.status for r in runs] == ["FAILED"]
    assert runs[0].asset_version_id is None
    assert s["db"].query(ApprovalRequest).count() == 0


def test_video_of_60_seconds_or_less_is_rejected(studio):
    s = studio

    def fast_talker(_wav, clip):  # every word said, but the whole script in about 45 seconds
        words, _ = _say(" ".join(LINES), 0, 0.5, step=0.22)
        return words if clip == 0 else []

    with pytest.raises(VideoEditError, match="60 giây"):
        edit_video(s["db"], folder_no="1", script_date=DAY, actor=_agent(s), recognizer=fast_talker)
    assert s["db"].query(ApprovalRequest).count() == 0


def test_folder_must_be_a_number_and_exist(studio):
    s = studio
    for bad in ("../1", "1/..", "abc"):
        with pytest.raises(VideoEditError):
            edit_video(s["db"], folder_no=bad, script_date=DAY, actor=_agent(s), recognizer=s["recognizer"])
    with pytest.raises(VideoEditError, match="Không có thư mục"):
        edit_video(s["db"], folder_no="9", script_date=DAY, actor=_agent(s), recognizer=s["recognizer"])
