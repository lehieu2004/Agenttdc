"""Agent E, the learning agent (ADR-0014): acceptance criteria 1–11 of the PRD, section 10.1."""
import json
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.db.models import (
    AppendOnlyError,
    AuditLog,
    QcReport,
    ScriptReview,
    ScriptVersion,
    User,
    UserRole,
    VideoEditRun,
)
from app.learning import metrics, notes, rules, service, sources
from app.learning.models import (
    DA_XAC_NHAN,
    DE_XUAT,
    DIEN_DAT,
    NGUNG_AP_DUNG,
    TU_CHOI,
    ChannelNote,
    FeedbackPoint,
    LearningReport,
    StyleRule,
    StyleRuleEvent,
    VideoMetric,
)
from app.services import telegram_bot, telegram_service
from app.services.auth_service import create_session
from app.services.script_service import script_hash

ROOT = Path(__file__).resolve().parents[2]
CHAT = "42"
SUNDAY = date(2026, 12, 27)  # day 27: not a clean-up week


@pytest.fixture()
def ctx(client_and_actors, tmp_path, monkeypatch: pytest.MonkeyPatch):
    client, actors = client_and_actors
    handbook = tmp_path / "so-tay.md"
    standard = tmp_path / "tieu-chuan.md"
    shutil.copyfile(ROOT / "docs" / "06-content" / "so-tay-bien-tap.md", handbook)
    shutil.copyfile(ROOT / "docs" / "06-content" / "tieu-chuan-dung-tdc.md", standard)
    monkeypatch.setattr(settings, "content_handbook_path", str(handbook))
    monkeypatch.setattr(settings, "editing_standard_path", str(standard))
    monkeypatch.setattr(settings, "tiktok_metrics_dir", str(tmp_path / "tiktok"))
    monkeypatch.setattr(settings, "sample_video_dir", str(tmp_path / "mau"))
    monkeypatch.setattr(settings, "youtube_refresh_token", "")
    sent: list[tuple[str, dict]] = []

    def fake_api(token, method, **params):
        sent.append((method, params))
        return {}

    monkeypatch.setattr(telegram_service, "call_api", fake_api)
    monkeypatch.setattr(telegram_bot, "call_api", fake_api)

    with actors["session_factory"]() as db:
        for key, username, role in (("learning", "learning_agent", UserRole.LEARNING_AGENT),
                                    ("qc", "qc_agent", UserRole.QC_AGENT)):
            user = User(username=username, display_name=username, role=role.value)
            db.add(user)
            db.flush()
            actors[f"{key}_id"] = user.id
            actors[f"{key}_hdr"] = {"Authorization": f"Bearer {create_session(db, user)}"}
        db.commit()

    class Ctx:
        pass

    c = Ctx()
    c.client, c.actors, c.sent, c.handbook, c.standard, c.tmp = client, actors, sent, handbook, standard, tmp_path
    c.db = actors["session_factory"]
    return c


def _user(db, user_id) -> User:
    return db.get(User, user_id)


def _item(day: str, text: str) -> dict:
    return {"date": day, "title": f"Bài {day}", "script": {"lines": [{"say": text, "show": ""}]}}


def _revision_pair(db, director_id: str, day: str, before: str, after: str, note: str, at: datetime) -> None:
    """What Agent B keeps when the Director presses "Cần sửa" and the AI writes again."""
    a, b = _item(day, before), _item(day, after)
    db.add(ScriptVersion(script_date=day, script_sha256=script_hash(a), origin="AI", captured_on="SENT",
                         title=a["title"], content=json.dumps(a, ensure_ascii=False), created_at=at))
    db.add(ScriptReview(script_date=day, script_sha256=script_hash(a), status="REVISION_REQUIRED", note=note,
                        channel="telegram", decided_by=director_id, created_at=at + timedelta(minutes=5)))
    db.add(ScriptVersion(script_date=day, script_sha256=script_hash(b), origin="AI", captured_on="SENT",
                         title=b["title"], content=json.dumps(b, ensure_ascii=False), created_at=at + timedelta(hours=1)))


def _point(db, content_key: str, summary: str, *, one_off=False, kind=DIEN_DAT, topic="MO_DAU") -> FeedbackPoint:
    p = FeedbackPoint(source_id=f"T:{content_key}:{summary}", source_kind="CAN_SUA", content_key=content_key,
                      kind=kind, topic=topic, before_text="trước", after_text="sau", summary=summary,
                      one_off=one_off, source_at="2026-12-20T10:00:00", extracted_by="test")
    db.add(p)
    db.commit()
    return p


def _propose(db, ctx, ids, text="Câu mở đầu nêu con số trước, giải thích sau.", today=SUNDAY):
    return rules.propose(db, _user(db, ctx.actors["learning_id"]), kind=DIEN_DAT, text=text, evidence_ids=ids,
                         example_before="Hôm nay nói về giá", example_after="Giá Robusta tăng 12%", today=today)


def _outside_markers(text: str) -> str:
    start, end = text.index(rules.MARK_START), text.index(rules.MARK_END)
    return text[:start] + text[end:]


# ---- 12 pairs, 3 repeated kinds of edit, 4 one-off requests -------------------------------------

PATTERNS = {
    "2026-12-14": ("Đưa con số lên câu đầu", False), "2026-12-15": ("Đưa con số lên câu đầu", False),
    "2026-12-16": ("Đưa con số lên câu đầu", False),
    "2026-12-17": ("Bỏ từ thanh khoản, dùng lời thường", False), "2026-12-18": ("Bỏ từ thanh khoản, dùng lời thường", False),
    "2026-12-19": ("Kết bằng một câu hỏi cho người xem", False), "2026-12-20": ("Kết bằng một câu hỏi cho người xem", False),
    "2026-12-21": ("Kết bằng một câu hỏi cho người xem", False),
    "2026-12-22": ("Sửa tên công ty khách hàng", True), "2026-12-23": ("Sửa tên công ty khách hàng", True),
    "2026-12-24": ("Sửa tên công ty khách hàng", True), "2026-12-25": ("Sửa tên công ty khách hàng", True),
}
RULE_TEXT = {"Đưa con số lên câu đầu": "Câu mở đầu nêu con số trước, giải thích sau.",
             "Bỏ từ thanh khoản, dùng lời thường": "Không dùng từ thanh khoản; nói bằng lời thường.",
             "Kết bằng một câu hỏi cho người xem": "Kết video bằng một câu hỏi cho người xem."}


def fake_extractor(pair: dict) -> list[dict]:
    summary, one_off = PATTERNS[pair["content_key"].split(":")[1]]
    return [{"chu_de": "MO_DAU", "tom_tat": summary, "truoc": pair["before"][:40], "sau": pair["after"][:40],
             "rieng_bai_nay": one_off}]


def fake_grouper(context: dict) -> list[dict]:
    """Groups by identical summary, like a careful reader; plus two candidates code must refuse."""
    groups: dict[str, list[dict]] = {}
    for p in context["y_sua"]:
        groups.setdefault(p["tom_tat"], []).append(p)
    out = [{"loai": DIEN_DAT, "chu_de": "MO_DAU", "quy_tac": RULE_TEXT.get(s, s), "can_cu": [p["ma"] for p in ps],
            "vi_du": ps[0]["ma"], "pham_vi": "LAU_DAI", "ten_loai": "", "doi_con_so": "", "co_the_mau_thuan": "",
            "gop_cac_quy_tac": []} for s, ps in groups.items()]
    one_bai = context["y_sua"][0]
    out.append({"loai": DIEN_DAT, "chu_de": "KHAC", "quy_tac": "Chỉ một bài mà cũng thành quy tắc.",
                "can_cu": [one_bai["ma"], one_bai["ma"]], "vi_du": "", "pham_vi": "LAU_DAI", "ten_loai": "",
                "doi_con_so": "", "co_the_mau_thuan": "", "gop_cac_quy_tac": []})
    return out


def _seed_twelve(ctx) -> None:
    with ctx.db() as db:
        start = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)
        for n, day in enumerate(PATTERNS):
            _revision_pair(db, ctx.actors["director_id"], day, f"Hôm nay ta nói về giá cà phê bài {n}",
                           f"Giá Robusta vừa tăng 12% bài {n}", "Sửa giúp", start + timedelta(hours=3 * n))
        db.commit()


def _run(ctx, today=SUNDAY, **kw):
    with ctx.db() as db:
        return service.run_week(db, today, extractor=kw.pop("extractor", fake_extractor),
                                grouper=kw.pop("grouper", fake_grouper), studier=kw.pop("studier", lambda s: []), **kw)


# 5 — the learning loop proposes the repeated edits and nothing else

def test_twelve_pairs_give_exactly_three_rules_and_none_from_one_off_requests(ctx):
    _seed_twelve(ctx)
    report = _run(ctx)
    texts = sorted(r["text"] for r in report["proposed_this_week"])
    assert texts == sorted(RULE_TEXT.values())
    assert all(r["status"] == DE_XUAT for r in report["proposed_this_week"])
    assert report["run"]["extract"] == {"pairs": 12, "points": 12}
    refused = report["run"]["proposals"]["refused"]
    assert [r["quy_tac"] for r in refused] == ["Chỉ một bài mà cũng thành quy tắc."]
    with ctx.db() as db:
        assert all("tên công ty" not in r.text for r in db.scalars(select(StyleRule)))


def test_a_second_run_reads_nothing_twice_and_reproposes_nothing(ctx):
    _seed_twelve(ctx)
    _run(ctx)
    report = _run(ctx)
    assert report["run"]["extract"]["pairs"] == 0
    assert len(report["proposed_this_week"]) == 3  # the same three, not six
    with ctx.db() as db:
        assert db.scalar(select(func.count()).select_from(StyleRule)) == 3


def test_a_pair_with_no_edit_idea_is_remembered(ctx):
    _seed_twelve(ctx)
    _run(ctx, extractor=lambda pair: [])
    with ctx.db() as db:
        assert db.scalar(select(func.count()).select_from(FeedbackPoint)) == 12
    assert _run(ctx, extractor=lambda pair: [])["run"]["extract"]["pairs"] == 0


def test_claude_failing_leaves_the_pair_for_next_week(ctx):
    _seed_twelve(ctx)

    def broken(pair):
        raise service.ai.AiError("chưa có khóa Claude")

    report = _run(ctx, extractor=broken)
    assert report["run"]["extract"]["points"] == 0 and report["run"]["errors"]
    assert _run(ctx)["run"]["extract"]["pairs"] == 12


# 3 — evidence held by code

def test_evidence_from_one_script_is_refused_two_scripts_accepted(ctx):
    with ctx.db() as db:
        a1, a2 = _point(db, "kich-ban:2026-12-14", "x1"), _point(db, "kich-ban:2026-12-14", "x2")
        b = _point(db, "kich-ban:2026-12-15", "x3")
        with pytest.raises(rules.RuleError, match="2 kịch bản"):
            _propose(db, ctx, [a1.id, a2.id])
        with pytest.raises(rules.RuleError, match="2 lần sửa"):
            _propose(db, ctx, [a1.id])
        assert _propose(db, ctx, [a1.id, b.id]).status == DE_XUAT


def test_a_one_off_request_never_counts_as_evidence(ctx):
    with ctx.db() as db:
        a = _point(db, "kich-ban:2026-12-14", "x")
        b = _point(db, "kich-ban:2026-12-15", "y", one_off=True)
        c = _point(db, "kich-ban:2026-12-16", "z")
        with pytest.raises(rules.RuleError, match="riêng"):
            _propose(db, ctx, [a.id, b.id, c.id])


def test_unknown_or_mixed_kind_evidence_is_refused(ctx):
    with ctx.db() as db:
        a = _point(db, "kich-ban:2026-12-14", "x")
        v = _point(db, "video:t1", "y", kind="DUNG", topic="NHIP_CAT")
        with pytest.raises(rules.RuleError, match="khác"):
            _propose(db, ctx, [a.id, v.id])
        with pytest.raises(rules.RuleError, match="không tồn tại"):
            _propose(db, ctx, [a.id, "khong-co"])


# 4 — at most five a week

def test_the_sixth_proposal_of_a_week_is_refused(ctx):
    with ctx.db() as db:
        for n in range(5):
            a = _point(db, f"kich-ban:2026-12-1{n}", f"a{n}")
            b = _point(db, f"kich-ban:2026-12-2{n}", f"b{n}")
            _propose(db, ctx, [a.id, b.id], text=f"Quy tắc số {n}.")
        a, b = _point(db, "kich-ban:2026-12-30", "c"), _point(db, "kich-ban:2026-12-31", "d")
        with pytest.raises(rules.RuleError, match="đủ 5"):
            _propose(db, ctx, [a.id, b.id], text="Quy tắc thứ sáu.")
        assert _propose(db, ctx, [a.id, b.id], text="Quy tắc thứ sáu.", today=SUNDAY + timedelta(days=1)).code == "DD-006"


# 1 — only the Director decides

@pytest.mark.parametrize("who", ["learning", "admin", "agent", "qc"])
def test_nobody_but_the_director_decides_and_every_try_is_logged(ctx, who):
    with ctx.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        rule = _propose(db, ctx, [a.id, b.id])
        for action in ("XAC_NHAN", "TU_CHOI", "SUA_VA_XAC_NHAN", "NGUNG"):
            with pytest.raises(rules.RuleError, match="Chỉ Director"):
                rules.decide(db, _user(db, ctx.actors[f"{who}_id"]), rule.id, action, text="khác")
        db.refresh(rule)
        assert rule.status == DE_XUAT
        denied = db.scalars(select(AuditLog).where(AuditLog.action == "RULE_DECISION_DENIED")).all()
        assert len(denied) == 4


@pytest.mark.parametrize("who", ["learning", "admin", "agent", "qc"])
def test_the_decision_endpoint_refuses_everyone_but_the_director(ctx, who):
    with ctx.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        rule_id = _propose(db, ctx, [a.id, b.id]).id
    resp = ctx.client.post(f"/api/learning/rules/{rule_id}/decide", json={"action": "XAC_NHAN"},
                           headers=ctx.actors[f"{who}_hdr"])
    assert resp.status_code == 403
    with ctx.db() as db:
        assert db.get(StyleRule, rule_id).status == DE_XUAT
        assert db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == "RBAC_DENIED")) >= 1


def test_only_the_learning_agent_proposes(ctx):
    with ctx.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        with pytest.raises(rules.RuleError, match="Chỉ Agent Học hỏi"):
            rules.propose(db, _user(db, ctx.actors["director_id"]), kind=DIEN_DAT, text="Một quy tắc.",
                          evidence_ids=[a.id, b.id])
        ids = [a.id, b.id]
    body = {"kind": DIEN_DAT, "text": "Một quy tắc.", "evidence_ids": ids}
    assert ctx.client.post("/api/learning/rules", json=body, headers=ctx.actors["director_hdr"]).status_code == 403
    assert ctx.client.post("/api/learning/rules", json=body, headers=ctx.actors["learning_hdr"]).status_code == 200


def test_a_rule_cannot_be_changed_or_deleted_behind_the_decision(ctx):
    with ctx.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        rule = _propose(db, ctx, [a.id, b.id])
        rule.status = DA_XAC_NHAN
        with pytest.raises(AppendOnlyError):
            db.commit()
        db.rollback()
        rule = db.get(StyleRule, rule.id)
        rule.text = "Câu khác"
        with pytest.raises(AppendOnlyError):
            db.commit()
        db.rollback()
        db.delete(db.get(StyleRule, rule.id))
        with pytest.raises(AppendOnlyError):
            db.commit()


# 2 — kept forever

def test_feedback_points_events_metrics_notes_and_reports_are_append_only(ctx):
    with ctx.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        _propose(db, ctx, [a.id, b.id])
        db.add(VideoMetric(platform="TIKTOK", post_id="p", measured_on="2026-12-20", source="TEP_TAI_TAY"))
        db.add(LearningReport(week_start="2026-12-14", content="{}"))
        db.commit()
        notes.add_note(db, _user(db, ctx.actors["director_id"]), aspect="MO_DAU", observation="Mở bằng câu hỏi.")
        for model in (FeedbackPoint, StyleRuleEvent, VideoMetric, ChannelNote, LearningReport):
            row = db.scalars(select(model)).first()
            setattr(row, "created_at", datetime(2020, 1, 1, tzinfo=timezone.utc))
            with pytest.raises(AppendOnlyError):
                db.commit()
            db.rollback()
            db.delete(db.scalars(select(model)).first())
            with pytest.raises(AppendOnlyError):
                db.commit()
            db.rollback()


def test_the_weekly_run_writes_nothing_into_agent_b_c_d_tables(ctx):
    _seed_twelve(ctx)
    with ctx.db() as db:
        before = [db.scalar(select(func.count()).select_from(m)) for m in (ScriptVersion, ScriptReview, VideoEditRun, QcReport)]
    _run(ctx)
    with ctx.db() as db:
        after = [db.scalar(select(func.count()).select_from(m)) for m in (ScriptVersion, ScriptReview, VideoEditRun, QcReport)]
    assert before == after


# 6 — confirmed rules reach the handbook and the standard; nothing else in them changes

def test_confirming_writes_the_handbook_between_markers_only(ctx):
    original = ctx.handbook.read_bytes()
    with ctx.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        rule = _propose(db, ctx, [a.id, b.id])
        rules.decide(db, _user(db, ctx.actors["director_id"]), rule.id, "XAC_NHAN", note="Đúng ý")
    raw = ctx.handbook.read_bytes()
    text = raw.decode("utf-8")
    assert "**DD-001** — Câu mở đầu nêu con số trước, giải thích sau." in text
    assert "Giá Robusta tăng 12%" in text and "mọi video" in text
    assert _outside_markers(text) == _outside_markers(original.decode("utf-8"))  # byte for byte
    assert (b"\r\n" in original) == (raw.count(b"\n") == raw.count(b"\r\n"))  # the file's own line endings
    assert "(Chưa có quy tắc nào.)" in ctx.standard.read_text(encoding="utf-8")  # writing rules stay out of it

    with ctx.db() as db:
        rules.decide(db, _user(db, ctx.actors["director_id"]), rule.id, "NGUNG")
    assert ctx.handbook.read_bytes() == original


def test_rewording_then_confirming_keeps_both_texts_in_history(ctx):
    with ctx.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        rule_id = _propose(db, ctx, [a.id, b.id]).id
    resp = ctx.client.post(f"/api/learning/rules/{rule_id}/decide",
                           json={"action": "SUA_VA_XAC_NHAN", "text": "Mở đầu bằng con số."},
                           headers=ctx.actors["director_hdr"])
    assert resp.status_code == 200
    out = resp.json()
    assert out["status"] == DA_XAC_NHAN and out["text"] == "Mở đầu bằng con số."
    assert out["events"][-1]["old_text"] == "Câu mở đầu nêu con số trước, giải thích sau."
    assert "Mở đầu bằng con số." in ctx.handbook.read_text(encoding="utf-8")
    again = ctx.client.post(f"/api/learning/rules/{rule_id}/decide", json={"action": "TU_CHOI"},
                            headers=ctx.actors["director_hdr"])
    assert again.status_code == 409


def test_editing_rules_go_to_the_standard(ctx):
    with ctx.db() as db:
        a = _point(db, "video:t1", "Cắt nhanh hơn", kind="DUNG", topic="NHIP_CAT")
        b = _point(db, "video:t2", "Cắt nhanh hơn", kind="DUNG", topic="NHIP_CAT")
        rule = rules.propose(db, _user(db, ctx.actors["learning_id"]), kind="DUNG", text="Không để cảnh dài quá 4 giây.",
                             evidence_ids=[a.id, b.id], standard_change="khoảng lặng tối đa 0,6 → 0,4 giây")
        rules.decide(db, _user(db, ctx.actors["director_id"]), rule.id, "XAC_NHAN")
    text = ctx.standard.read_text(encoding="utf-8")
    assert "**DG-001** — Không để cảnh dài quá 4 giây." in text and "cần bản tiêu chuẩn mới" in text


def test_monthly_merge_retires_the_merged_rules_when_confirmed(ctx):
    with ctx.db() as db:
        director = _user(db, ctx.actors["director_id"])
        codes = []
        for n in range(2):
            a, b = _point(db, f"kich-ban:2026-12-1{n}", f"a{n}"), _point(db, f"kich-ban:2026-12-2{n}", f"b{n}")
            r = _propose(db, ctx, [a.id, b.id], text=f"Quy tắc cũ {n}.")
            rules.decide(db, director, r.id, "XAC_NHAN")
            codes.append(r.code)
        merged = rules.propose(db, _user(db, ctx.actors["learning_id"]), kind=DIEN_DAT, text="Quy tắc gộp.",
                               evidence_ids=[], replaces_codes=codes, today=SUNDAY + timedelta(days=7))
        rules.decide(db, director, merged.id, "XAC_NHAN")
        assert [r.code for r in rules.active_rules(db)] == [merged.code]
        assert {r.status for r in db.scalars(select(StyleRule).where(StyleRule.code.in_(codes)))} == {NGUNG_AP_DUNG}


# 7 — TikTok file

TIKTOK_CSV = (
    "Video link,Video title,Post time,Total views,Average watch time,Watched full video,Likes,Comments,Shares,New followers\n"
    "https://www.tiktok.com/@tdc/video/1,Bài 2026-12-14,2026-12-14,\"1,234\",12.5s,42%,80,5,3,7\n"
    "https://www.tiktok.com/@tdc/video/2,Giá cà phê,14/12/2026,2.5K,0:15,0.3,10,1,0,1\n"
    "https://www.tiktok.com/@tdc/video/2,Giá cà phê,14/12/2026,2.5K,0:15,0.3,10,1,0,1\n"
    "https://www.tiktok.com/@tdc/video/3,Lỗi,2026-12-15,nhiều,10,20%,1,1,1,1\n"
)


def test_tiktok_file_saves_good_rows_skips_duplicates_lists_bad_rows(ctx):
    folder = ctx.tmp / "tiktok"
    folder.mkdir()
    (folder / "tuan-51.csv").write_text(TIKTOK_CSV, encoding="utf-8-sig")
    (folder / "tuan-51.xlsx").write_bytes(b"PK")
    with ctx.db() as db:
        out = {r["file"]: r for r in metrics.import_tiktok_folder(db, SUNDAY)}
        rows = db.scalars(select(VideoMetric).order_by(VideoMetric.post_id)).all()
    assert out["tuan-51.csv"]["saved"] == 2 and out["tuan-51.csv"]["skipped"] == 1
    assert out["tuan-51.csv"]["errors"] == ["Dòng 5: không đọc được số “nhiều”"]
    assert "CSV" in out["tuan-51.xlsx"]["errors"][0]
    first, second = rows
    assert (first.views, first.avg_watch_sec, first.completion_pct, first.new_followers) == (1234, 12.5, 42.0, 7)
    assert (second.views, second.avg_watch_sec, second.completion_pct, second.posted_on) == (2500, 15.0, 30.0, "2026-12-14")
    with ctx.db() as db:
        assert metrics.import_tiktok_folder(db, SUNDAY) == [out["tuan-51.xlsx"]]  # the CSV is not read twice


def test_youtube_numbers_from_the_official_reports(ctx, monkeypatch):
    monkeypatch.setattr(settings, "youtube_client_id", "x.apps.googleusercontent.com")
    monkeypatch.setattr(settings, "youtube_client_secret", "s")
    monkeypatch.setattr(settings, "youtube_refresh_token", "r")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "t"})
        assert request.headers["Authorization"] == "Bearer t"
        if request.url.host == "youtubeanalytics.googleapis.com":
            assert request.url.params["ids"] == "channel==MINE"
            names = ["video", "views", "averageViewDuration", "averageViewPercentage", "likes", "comments",
                     "shares", "subscribersGained"]
            return httpx.Response(200, json={"columnHeaders": [{"name": n} for n in names],
                                             "rows": [["abc", 900, 31, 55.5, 40, 3, 2, 6]]})
        return httpx.Response(200, json={"items": [{"id": "abc", "snippet": {
            "title": "Giá cà phê", "publishedAt": "2026-12-20T10:00:00Z"}}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with ctx.db() as db:
        assert metrics.fetch_youtube(db, SUNDAY, client=client)["saved"] == 1
        assert metrics.fetch_youtube(db, SUNDAY, client=client)["skipped"] == 1
        row = db.scalars(select(VideoMetric)).one()
    assert (row.platform, row.views, row.completion_pct, row.posted_on) == ("YOUTUBE", 900, 55.5, "2026-12-20")


def test_youtube_not_connected_is_not_an_error(ctx):
    with ctx.db() as db:
        assert metrics.fetch_youtube(db, SUNDAY)["not_connected"] is True


# 8 — Telegram buttons

def _press(ctx, data: str, from_id: str = CHAT):
    update = {"callback_query": {"id": "q", "data": data, "from": {"id": int(from_id)},
                                 "message": {"message_id": 7, "chat": {"id": int(from_id)}}}}
    with ctx.db() as db:
        telegram_bot.handle_update(db, update)


@pytest.fixture()
def telegram(ctx, monkeypatch):
    monkeypatch.setattr(settings, "telegram_bot_token", "x")
    monkeypatch.setattr(settings, "telegram_chat_id", CHAT)
    return ctx


def test_report_and_proposals_are_sent_with_buttons(telegram):
    _seed_twelve(telegram)
    report = _run(telegram)
    texts = [p["text"] for m, p in telegram.sent if m == "sendMessage"]
    assert texts[0].startswith("📚 Báo cáo học hỏi tuần 21/12–27/12") and settings.dashboard_url in texts[0]
    buttons = [p["reply_markup"]["inline_keyboard"][0] for m, p in telegram.sent if "reply_markup" in p]
    assert len(buttons) == 3
    assert [b["text"] for b in buttons[0]] == ["✅ Xác nhận", "❌ Từ chối"]
    assert {b[0]["callback_data"] for b in buttons} == {f"rule:ok:{r['id']}" for r in report["proposed_this_week"]}


def test_telegram_buttons_work_only_from_the_director_chat_and_only_once(telegram):
    with telegram.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        rule_id = _propose(db, telegram, [a.id, b.id]).id
    _press(telegram, f"rule:ok:{rule_id}", from_id="99")
    with telegram.db() as db:
        assert db.get(StyleRule, rule_id).status == DE_XUAT
    _press(telegram, f"rule:ok:{rule_id}")
    _press(telegram, f"rule:no:{rule_id}")
    with telegram.db() as db:
        assert db.get(StyleRule, rule_id).status == DA_XAC_NHAN
        events = db.scalars(select(StyleRuleEvent).where(StyleRuleEvent.rule_id == rule_id)).all()
        assert [(e.action, e.channel) for e in events] == [("DE_XUAT", "agent"), ("XAC_NHAN", "telegram")]
    replies = [p["text"] for m, p in telegram.sent if m == "sendMessage"]
    assert replies == ["✅ Đã xác nhận quy tắc DD-001.", "⚠️ Quy tắc DD-001 đã được quyết định rồi."]
    assert "DD-001" in telegram.handbook.read_text(encoding="utf-8")


def test_telegram_reject(telegram):
    with telegram.db() as db:
        a, b = _point(db, "kich-ban:2026-12-14", "x"), _point(db, "kich-ban:2026-12-15", "y")
        rule_id = _propose(db, telegram, [a.id, b.id]).id
    _press(telegram, f"rule:no:{rule_id}")
    with telegram.db() as db:
        assert db.get(StyleRule, rule_id).status == TU_CHOI


# 9 — other channels: method, not content

def test_a_long_quote_is_refused_and_a_link_must_be_https(ctx):
    long_quote = "“" + " ".join(["chữ"] * 16) + "”"
    with ctx.db() as db:
        director = _user(db, ctx.actors["director_id"])
        with pytest.raises(notes.NoteError, match="15 chữ"):
            notes.add_note(db, director, aspect="MO_DAU", observation=f"Họ mở bằng {long_quote}")
        with pytest.raises(notes.NoteError, match="https"):
            notes.add_note(db, director, aspect="MO_DAU", observation="Mở bằng câu hỏi.", link="javascript:x")
        ok = "“" + " ".join(["chữ"] * 15) + "”"
        assert notes.add_note(db, director, aspect="MO_DAU", observation=f"Mở bằng {ok}").written_by == "DIRECTOR"
    resp = ctx.client.post("/api/learning/notes", json={"aspect": "NHIP_DUNG", "observation": "Cắt 2 giây một lần."},
                           headers=ctx.actors["agent_hdr"])
    assert resp.status_code == 403


def test_studying_a_sample_drops_notes_that_copy_the_speech(ctx):
    folder = ctx.tmp / "mau" / "Kenh A"
    folder.mkdir(parents=True)
    (folder / "01.mp4").write_bytes(b"x")
    speech = "xin chào các bạn hôm nay chúng ta cùng tìm hiểu vì sao giá cà phê lại tăng mạnh như vậy"

    def studier(sample):
        assert sample["so_do"]["lan_cat_moi_phut"] == 28.0
        return [{"phan": "MO_DAU", "nhan_xet": "Mở bằng câu hỏi vì sao, trả lời ngay trong 3 giây."},
                {"phan": "CACH_KE", "nhan_xet": "Nói: " + speech}]

    with ctx.db() as db:
        out = notes.study_folder(db, _user(db, ctx.actors["learning_id"]), studier,
                                 measurer=lambda p: {"lan_cat_moi_phut": 28.0}, listener=lambda p: speech)
        assert out == [{"file": str(Path("Kenh A") / "01.mp4"), "saved": 1, "dropped": 1}]
        saved = db.scalars(select(ChannelNote)).one()
        assert saved.channel == "Kenh A" and saved.written_by == "AGENT_E" and speech not in saved.observation
        assert notes.study_folder(db, _user(db, ctx.actors["learning_id"]), studier,
                                  measurer=lambda p: {}, listener=lambda p: "") == []  # not studied twice


# report and page

def test_a_week_with_no_data_still_reports_and_says_so(telegram):
    report = _run(telegram)
    assert report["proposed_this_week"] == []
    assert "chưa đề xuất quy tắc" in report["no_proposal_reason"]
    sent = [p["text"] for m, p in telegram.sent if m == "sendMessage"]
    assert len(sent) == 1 and "chưa đề xuất quy tắc" in sent[0]
    with telegram.db() as db:
        assert db.scalar(select(func.count()).select_from(LearningReport)) == 1


def test_script_numbers_first_time_approvals_and_edit_size(ctx):
    _seed_twelve(ctx)
    with ctx.db() as db:
        day = "2026-12-26"
        item = _item(day, "Một kịch bản tốt")
        db.add(ScriptReview(script_date=day, script_sha256=script_hash(item), status="APPROVED", note="",
                            channel="web", decided_by=ctx.actors["director_id"],
                            created_at=datetime(2026, 12, 26, 3, tzinfo=timezone.utc)))
        db.commit()
        first_week = service.script_stats(db, date(2026, 12, 14))
        next_week = service.script_stats(db, date(2026, 12, 21))
    # the 12 revision requests fall from 19:05 on Sunday 13/12 (Vietnam time), 3 hours apart: 10 in week 14/12
    assert (first_week["scripts_decided"], first_week["revision_requests"], first_week["approved_first_time"]) == (10, 10, 0)
    assert 0 < first_week["avg_edit_size_pct"] <= 100
    assert (next_week["scripts_decided"], next_week["approved_first_time"], next_week["approved_first_pct"]) == (1, 1, 100.0)


def test_edit_size():
    assert sources.edit_size("a b c d", "a b c d") == 0
    assert sources.edit_size("a b", "c d") == 100


def test_the_page_shows_report_rules_pairs_and_notes(ctx):
    _seed_twelve(ctx)
    _run(ctx)
    resp = ctx.client.get("/api/learning/overview", headers=ctx.actors["director_hdr"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["report"]["week_start"] == "2026-12-21"
    assert len(body["rules"]) == 3 and body["rules"][0]["evidence"]
    assert len(body["pairs"]) == 12 and body["pairs"][0]["before"]
    assert body["limits"] == {"per_week": 5, "full_at": 40}
    assert ctx.client.get("/api/learning/overview").status_code == 401
