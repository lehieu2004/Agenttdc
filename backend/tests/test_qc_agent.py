"""Agent D, quality control (ADR-0013): independent checks, a kept report, and no way around the Director."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.db.models import AppendOnlyError, ApprovalRequest, QcReport, User, UserRole, VideoEditRun
from app.qc import checks, numbers, rules
from app.qc.service import QcError, check_version, override, qc_user
from app.services import script_service
from app.services.approval_engine import decide_approval, release_asset, submit_for_review
from app.video import align
from app.video.service import edit_video
from test_video_editor import DAY, LINES, STEP, _agent, _say, studio  # noqa: F401 — studio is a fixture

TODAY = datetime(2026, 12, 15, tzinfo=timezone.utc)


# ---------- numbers said in words ----------

@pytest.mark.parametrize("text,value,unit", [
    ("bốn nghìn năm trăm đô la một tấn", 4500, "USD"),
    ("bốn nghìn năm trăm đô", 4500, "USD"),
    ("4.500 USD", 4500, "USD"),
    ("một triệu hai trăm nghìn tấn", 1_200_000, "tấn"),
    ("hai nghìn tư đô la", 2400, "USD"),
    ("hai nghìn rưỡi đô la", 2500, "USD"),
    ("mười hai phẩy năm phần trăm", 12.5, "%"),
    ("hai phẩy không năm phần trăm", 2.05, "%"),
    ("giảm 2,5%", 2.5, "%"),
    ("sáu mươi mốt phần trăm", 61, "%"),
    ("hai mươi lăm nghìn đồng", 25_000, "VND"),
    ("một trăm năm mươi triệu đồng", 150_000_000, "VND"),
    ("một trăm linh năm tấn", 105, "tấn"),
    ("ba trăm tư đô", 340, "USD"),
    ("chín mươi nghìn", 90_000, ""),
    ("một nghìn tám trăm triệu đô la", 1_800_000_000, "USD"),
    ("ba trăm hai mươi cent", 320, "cent"),
    ("một tỷ đồng", 1_000_000_000, "VND"),
    ("hai triệu rưỡi bao", 2_500_000, "bao"),
    ("1.250.000 tấn", 1_250_000, "tấn"),
    ("mười lăm phần trăm", 15, "%"),
    ("bảy mươi tám ki lô", 78, "kg"),
])
def test_amounts_are_read_from_words(text, value, unit):
    found = numbers.amounts(text)
    assert [(round(a.value, 4), a.unit) for a in found] == [(value, unit)]


@pytest.mark.parametrize("text", [
    "năm hai nghìn không trăm hai mươi sáu", "ngày mười hai tháng mười một", "ba việc bạn làm ngay",
    "đầu tư cho kho", "một tấn cà phê", "năm 2026", "vụ 2025", "hai mươi năm qua",
])
def test_dates_counts_and_words_are_not_figures(text):
    assert numbers.amounts(text) == []


# ---------- phrase lists come from the handbook ----------

def test_lists_are_read_from_the_handbook():
    r = rules.load()
    assert len(r.banned) == 35 and "nên mua vào" in r.banned and "x2 tài khoản" in r.banned
    assert len(r.review) == 16 and "đòn bẩy" in r.review and "nên mua vào" not in r.review
    assert r.disclaimer.startswith("Nội dung chỉ để tham khảo, không phải lời khuyên mua bán.")
    assert len(r.version) == 64
    # Agent B's script-check reads the same banned list, and none of the "needs a look" phrases.
    from app.services.script_history import banned_phrases
    assert banned_phrases() == list(r.banned)


@pytest.mark.parametrize("text,how", [
    ("Giá CHẮC CHẮN   sẽ tăng trong tháng tới.", "exact"),
    ("gia chac chan se tang", "no_accents"),
    ("Giá có thể sẽ tăng nếu Brazil mất mùa.", None),
])
def test_banned_phrase_spelling(text, how):
    assert rules.find("chắc chắn sẽ tăng", text) == how


def test_word_boundaries_avoid_false_hits():
    assert rules.find("mua ngay", "Doanh nghiệp mua ngay khi giá về vùng thấp") == "exact"
    # "Lại chắc" only looks like "lãi chắc" without accents: a human looks, it is not blocked.
    assert rules.find("lãi chắc", "Lại chắc chắn hơn") == "no_accents"
    assert rules.find("bán ngay", "bán ngayx") is None


# ---------- checks on crafted inputs: every planted fault is caught by its own item ----------

def _ok_info(**kw) -> dict:
    info = {"width": 1080, "height": 1920, "fps": 30, "video_codec": "h264", "audio_codec": "aac",
            "audio_rate": 48000, "duration_sec": 85.0}
    info.update(kw)
    return info


def _by(items, ma):
    return next(i for i in items if i["ma"] == ma)


def _tech(info=None, **kw):
    args = dict(loudness={"loudness_lufs": -14.0, "true_peak_db": -1.5}, silences=[], long_mutes=[], black_start=0,
                cues=[{"start": 0.5, "end": 2.0, "text": "Giá cà phê tuần này"}],
                overlays=[{"kind": "BIG", "text": "X", "start": 0.0, "end": 2.5}],
                metrics={"subtitle_size": 64, "subtitle_bottom_px": 420})
    args.update(kw)
    return checks.technical(info or _ok_info(), **args)


def test_technical_faults():
    assert all(i["ket_qua"] == "DAT" for i in _tech() if i["ma"] != "K10")
    assert _by(_tech(_ok_info(width=1920, height=1080)), "K1")["muc"] == "CHAN"
    assert _by(_tech(_ok_info(duration_sec=59.0)), "K3")["muc"] == "CHAN"
    assert _by(_tech(_ok_info(duration_sec=60.0)), "K3")["ket_qua"] == "CHUA_DAT"  # must be longer than 60
    assert _by(_tech(_ok_info(audio_codec=None)), "K5")["muc"] == "CHAN"
    assert _by(_tech(long_mutes=[(20.0, 24.0)]), "K5")["muc"] == "CHAN"
    assert _by(_tech(loudness={"loudness_lufs": -20.0, "true_peak_db": 0.0}), "K6")["muc"] == "CANH_BAO"
    long_cue = [{"start": 0.0, "end": 7.0, "text": "một câu rất dài " * 6}]
    assert _by(_tech(cues=long_cue), "K8")["ket_qua"] == "CHUA_DAT"
    assert _by(_tech(overlays=[]), "K9")["ket_qua"] == "CHUA_DAT"
    assert _by(_tech(), "K10")["ket_qua"] == "CAN_NGUOI_XEM"


def _script(lines, shows=None, sources=None, title="Tiêu đề"):
    shows = shows or [""] * len(lines)
    return {"date": DAY, "title": title, "sources": sources or [],
            "script": {"lines": [{"say": s, "show": sh} for s, sh in zip(lines, shows)]}}


def _cues(lines):
    return [{"start": i * 3.0, "end": i * 3.0 + 2.5, "text": line} for i, line in enumerate(lines)]


def _heard(text):
    words, _ = _say(text, 0, 0.5, STEP)
    return words


SCRIPT = ["Giá Robusta tuần này lên bốn nghìn năm trăm đô la một tấn theo MXV.",
          "Doanh nghiệp rang xay nên tính trước chi phí nguyên liệu cho quý tới.",
          "Bạn đang chốt giá đầu vào thế nào? Viết dưới bình luận nhé."]


def test_script_match_faults():
    item = _script(SCRIPT, shows=["Chữ lớn: GIÁ LÊN", "", ""])
    good = checks.script_match((True, "ok"), item, _cues(SCRIPT), [{"kind": "BIG", "text": "GIÁ LÊN", "start": 0, "end": 2}],
                               _heard(" ".join(SCRIPT)), "")
    assert {i["ma"]: i["ket_qua"] for i in good} == {"S1": "DAT", "S2": "DAT", "S3": "DAT", "S4": "DAT", "S5": "DAT",
                                                    "S6": "DAT"}
    added = _cues(SCRIPT[:2] + [SCRIPT[2] + " mua ngay kẻo lỡ"])
    assert _by(checks.script_match((True, ""), item, added, [], None, ""), "S2")["muc"] == "CHAN"
    missing = _cues(SCRIPT[:2])
    s3 = _by(checks.script_match((True, ""), item, missing, [], None, ""), "S3")
    assert s3["muc"] == "CHAN" and s3["bang_chung"]["cau_thieu"] == [3]
    strange = [{"kind": "BIG", "text": "LÃI CHẮC 30%", "start": 0, "end": 2}]
    assert _by(checks.script_match((True, ""), item, _cues(SCRIPT), strange, None, ""), "S6")["muc"] == "CHAN"
    assert _by(checks.script_match((False, "sửa"), item, _cues(SCRIPT), [], None, ""), "S1")["muc"] == "CHAN"
    # Said something else entirely: blocked. Said a few extra words: a human listens.
    off = _by(checks.script_match((True, ""), item, _cues(SCRIPT), [], _heard("hôm nay trời đẹp " * 15), ""), "S4")
    assert off["muc"] == "CHAN"
    extra = checks.script_match((True, ""), item, _cues(SCRIPT), [],
                                _heard(SCRIPT[0] + " các bạn nhớ theo dõi kênh tôi nữa nhé " + " ".join(SCRIPT[1:])), "")
    assert _by(extra, "S5")["ket_qua"] == "CAN_NGUOI_XEM"
    # Could not hear: never a pass.
    assert _by(checks.script_match((True, ""), item, _cues(SCRIPT), [], None, ""), "S4")["ket_qua"] == "CAN_NGUOI_XEM"


def _fact(value=4500, status="VERIFIED", terms="DUOC_DANG_CONG_KHAI", period="2026-12-11", age_days=2):
    return {"value": value, "unit": "USD/tấn", "period": period, "status": status, "terms": terms,
            "published_at": TODAY - timedelta(days=age_days), "citation": "theo MXV"}


def test_figure_faults():
    item = _script(SCRIPT, sources=[{"fact_id": "abcd1234", "source": "theo MXV"}])
    good = checks.figures(item, {"abcd1234": _fact()}, TODAY)
    assert {i["ma"]: i["ket_qua"] for i in good} == {k: "DAT" for k in ("N1", "N2", "N3", "N4", "N5", "N6")}
    assert _by(checks.figures(item, {"abcd1234": _fact(value=4200)}, TODAY), "N1")["ket_qua"] == "CAN_NGUOI_XEM"
    assert _by(checks.figures(item, {"abcd1234": _fact(status="CONFLICT")}, TODAY), "N2")["muc"] == "CHAN"
    assert _by(checks.figures(item, {}, TODAY), "N2")["muc"] == "CHAN"
    assert _by(checks.figures(item, {"abcd1234": _fact(terms="DUOC_DUNG_NOI_BO")}, TODAY), "N3")["muc"] == "CHAN"
    assert _by(checks.figures(item, {"abcd1234": _fact(terms="CHUA_KIEM_TRA")}, TODAY), "N3")["muc"] == "CHAN"
    assert _by(checks.figures(item, {"abcd1234": _fact(age_days=10)}, TODAY), "N5")["muc"] == "CANH_BAO"
    dated = _script(["Theo MXV ngày 5 tháng 12, Robusta ở mức bốn nghìn năm trăm đô la một tấn."] + SCRIPT[1:],
                    sources=[{"fact_id": "abcd1234"}])
    assert _by(checks.figures(dated, {"abcd1234": _fact()}, TODAY), "N4")["muc"] == "CHAN"
    web = _script(SCRIPT, sources=[{"source": "báo X", "chưa qua kho": True}])
    assert _by(checks.figures(web, {}, TODAY), "N6")["ket_qua"] == "CAN_NGUOI_XEM"
    example = _script(["Tôi ví dụ bạn mua hai nghìn tấn giá ba nghìn đô."] + SCRIPT[1:])
    assert _by(checks.figures(example, {}, TODAY), "N1")["ket_qua"] == "DAT"


def _comply(places, overlays=None, duration=85.0, flags=()):
    r = rules.load()
    legal = [{"kind": "LEGAL", "text": r.disclaimer, "start": duration - 4.0, "end": duration}]
    return checks.compliance(r, places, legal if overlays is None else overlays, duration,
                             list(flags) if flags is not None else None, "chưa có khóa Claude")


def test_compliance_faults():
    clean = _comply({"lời thoại kịch bản": [(None, SCRIPT[0])]})
    assert {i["ma"]: i["ket_qua"] for i in clean} == {"T1": "DAT", "T2": "DAT", "T3": "DAT", "T4": "DAT", "T5": "DAT"}
    in_subs = _by(_comply({"phụ đề": [(12.0, "Giá chắc chắn sẽ tăng, bạn nên mua vào")]}), "T1")
    assert in_subs["muc"] == "CHAN" and in_subs["bang_chung"]["cau"][0]["giay"] == 12.0
    only_said = _by(_comply({"lời thoại kịch bản": [(None, SCRIPT[0])],
                             "lời nói thật": [(30.5, "anh em cứ tất tay vào cà phê")]}), "T1")
    assert only_said["muc"] == "CHAN" and only_said["bang_chung"]["cau"][0]["o"] == "lời nói thật"
    loose = _by(_comply({"phụ đề": [(3.0, "khong the lo duoc")]}), "T1")
    assert loose["ket_qua"] == "CAN_NGUOI_XEM"
    assert _by(_comply({"phụ đề": [(3.0, "Doanh nghiệp dùng đòn bẩy thế nào")]}), "T2")["ket_qua"] == "CAN_NGUOI_XEM"
    assert _by(_comply({"phụ đề": [(3.0, "Giá vàng hôm nay")]}), "T4")["ket_qua"] == "CAN_NGUOI_XEM"
    assert _by(_comply({}, overlays=[]), "T3")["muc"] == "CHAN"
    wrong = [{"kind": "LEGAL", "text": "Chỉ để tham khảo.", "start": 81.0, "end": 85.0}]
    assert _by(_comply({}, overlays=wrong), "T3")["muc"] == "CHAN"
    short = [{"kind": "LEGAL", "text": rules.load().disclaimer, "start": 83.0, "end": 85.0}]
    assert _by(_comply({}, overlays=short), "T3")["muc"] == "CHAN"
    assert _by(_comply({}, flags=None), "T5")["ket_qua"] == "CAN_NGUOI_XEM"  # Claude could not read: never a pass
    flagged = _by(_comply({}, flags=[{"cau": "Giá sẽ còn lên nữa", "ly_do": "khẳng định giá"}]), "T5")
    assert flagged["ket_qua"] == "CAN_NGUOI_XEM"


def test_footage_faults():
    rec = {"01.mp4": "a" * 64, "02.mp4": "b" * 64}
    assert {i["ket_qua"] for i in checks.footage(rec, dict(rec), "highpass=f=80,afftdn=nr=12")} == {"DAT"}
    assert _by(checks.footage(rec, {**rec, "01.mp4": "c" * 64}, ""), "G1")["muc"] == "CHAN"
    assert _by(checks.footage(rec, {**rec, "03.mp4": "d" * 64}, ""), "G1")["muc"] == "CHAN"
    assert _by(checks.footage(rec, None, ""), "G1")["muc"] == "CHAN"
    assert _by(checks.footage(rec, rec, "highpass=f=80,asetrate=52000"), "G2")["muc"] == "CHAN"


def test_verdict():
    item = checks.item
    assert checks.verdict([item("K1", "", "DAT", ""), item("K10", "", "CAN_NGUOI_XEM", "")]) == "DAT"
    assert checks.verdict([item("K6", "", "CHUA_DAT", "", "CANH_BAO")]) == "CAN_NGUOI_XEM"
    assert checks.verdict([item("T1", "", "CHUA_DAT", "", "CHAN"), item("K1", "", "DAT", "")]) == "CHUA_DAT"


# ---------- the whole way: Agent C → Agent D → Director ----------

def _flow(s, qc_words=None):
    """Edit with Agent C; Agent D hears qc_words (default: the script, once)."""
    def hear(_wav: Path, clip: int):
        return _heard(qc_words) if qc_words is not None else s["qc_recognizer"](_wav, clip)

    run = edit_video(s["db"], folder_no="1", script_date=DAY, actor=_agent(s), recognizer=s["recognizer"],
                     qc_recognizer=hear, qc_reader=lambda _t: [])
    req = s["db"].query(ApprovalRequest).filter_by(asset_version_id=run.asset_version_id).one()
    return run, req


def _latest(s, run):
    return (s["db"].query(QcReport).filter_by(asset_version_id=run.asset_version_id)
            .order_by(QcReport.created_at.desc()).first())


def test_good_video_reaches_the_director_with_its_report(studio):
    s = studio
    run, req = _flow(s)
    report = _latest(s, run)
    items = {i["ma"]: i for i in json.loads(report.items)}
    assert req.approval_status == "IN_REVIEW"
    assert report.outcome == "SUBMITTED" and report.verdict == "CAN_NGUOI_XEM"
    assert not [i for i in items.values() if i["muc"] == "CHAN"]
    for ma in ("K1", "K3", "K5", "S1", "S2", "S3", "S4", "S6", "N2", "N3", "T1", "T3", "T5", "G1", "G2", "G3"):
        assert items[ma]["ket_qua"] == "DAT", (ma, items[ma])
    assert {i["nhom"] for i in items.values()} == set(checks.GROUPS.values())
    assert items["T2"]["ket_qua"] == "CAN_NGUOI_XEM"  # the script says "lợi nhuận"
    assert report.file_sha256 and report.rules_version == rules.load().version
    # The end-of-video notice was put on by Agent C, from the handbook.
    legal = [o for o in json.loads(run.edit_list)["overlays"] if o["kind"] == "LEGAL"]
    assert legal and legal[0]["text"] == rules.load().disclaimer
    # On the Dashboard, next to the approve button.
    r = s["client"].get(f"/api/qc/versions/{run.asset_version_id}", headers=s["actors"]["director_hdr"])
    assert r.status_code == 200 and r.json()["report"]["verdict"] == "CAN_NGUOI_XEM"
    assert r.json()["report"]["items"][0]["ket_qua"] != "DAT"  # problems first
    # The Director still decides.
    r = s["client"].post(f"/api/approvals/{req.id}/decide", json={"decision": "APPROVED"},
                         headers=s["actors"]["director_hdr"])
    assert r.status_code == 200


def test_banned_phrase_said_on_camera_is_returned_and_only_the_director_can_send_it(studio):
    s = studio
    said = " ".join(LINES[:2]) + " anh em cứ tất tay vào đây " + " ".join(LINES[2:])
    run, req = _flow(s, qc_words=said)
    report = _latest(s, run)
    t1 = next(i for i in json.loads(report.items) if i["ma"] == "T1")
    assert t1["muc"] == "CHAN" and report.outcome == "RETURNED" and report.verdict == "CHUA_DAT"
    assert req.approval_status == "DRAFT"

    db = s["db"]
    agent_c = _agent(s)
    qc = qc_user(db)
    # Agent C cannot send its own video; Agent D cannot send it without a passing report.
    for who in (agent_c, qc):
        with pytest.raises(HTTPException) as e:
            submit_for_review(db, request_id=req.id, actor=who)
        assert e.value.status_code == 403
    r = s["client"].post(f"/api/approvals/{req.id}/submit", json={"note": ""}, headers=s["actors"]["agent_hdr"])
    assert r.status_code == 403
    # The Director can watch the returned draft (the exact file D checked); nobody else can.
    url = f"/api/qc/versions/{run.asset_version_id}/preview"
    r = s["client"].get(url, headers=s["actors"]["director_hdr"])
    assert r.status_code == 200 and hashlib.sha256(r.content).hexdigest() == report.file_sha256
    assert s["client"].get(url, headers=s["actors"]["agent_hdr"]).status_code == 403
    # Override needs the Director and a reason.
    with pytest.raises(QcError):
        override(db, run.asset_version_id, agent_c, "vẫn gửi")
    r = s["client"].post(f"/api/qc/versions/{run.asset_version_id}/override", json={"reason": " "},
                         headers=s["actors"]["director_hdr"])
    assert r.status_code == 400
    r = s["client"].post(f"/api/qc/versions/{run.asset_version_id}/override", json={"reason": "Nói đùa, tôi chịu"},
                         headers=s["actors"]["director_hdr"])
    assert r.status_code == 200, r.text
    assert r.json()["outcome"] == "DIRECTOR_OVERRIDE"
    db.expire_all()
    assert db.get(ApprovalRequest, req.id).approval_status == "IN_REVIEW"
    assert db.query(QcReport).filter_by(asset_version_id=run.asset_version_id).count() == 2


def test_agent_d_cannot_decide_release_or_rewrite_reports(studio):
    s = studio
    run, req = _flow(s)
    db = s["db"]
    qc = qc_user(db)
    for decision in ("APPROVED", "REJECTED", "REVISION_REQUIRED"):
        with pytest.raises(HTTPException) as e:
            decide_approval(db, request_id=req.id, decision=decision, actor=qc)
        assert e.value.status_code == 403
    with pytest.raises(HTTPException):
        release_asset(db, request_id=req.id, requested_scope="short_video_vertical", actor=qc)
    report = _latest(s, run)
    report.verdict = "DAT"
    with pytest.raises(AppendOnlyError):
        db.commit()
    db.rollback()
    db.delete(_latest(s, run))
    with pytest.raises(AppendOnlyError):
        db.commit()
    db.rollback()
    # Only the Director may ask for a new check or send anyway.
    for who in ("agent_hdr", "admin_hdr"):
        assert s["client"].post(f"/api/qc/versions/{run.asset_version_id}/check",
                                headers=s["actors"][who]).status_code == 403
    # Agent D never submits work that is not an edited video.
    from app.db.models import AssetVersion, Task
    other = Task(title="Bản tin", description="", department_id=s["actors"]["dept_id"], target_scope="x",
                 created_by_id=s["actors"]["director_id"], assigned_agent_code="market_data_agent")
    db.add(other)
    db.flush()
    asset = AssetVersion(task_id=other.id, version_number=1, version_id=f"{other.id[:8]}-v1", approval_scope="x",
                         artifact_uri=f"local://media/{other.id}/a.md", created_by_id=qc.id)
    db.add(asset)
    db.flush()
    other_req = ApprovalRequest(task_id=other.id, asset_version_id=asset.id, version_id=asset.version_id,
                                approval_scope="x", submitted_by_id=qc.id)
    db.add(other_req)
    db.commit()
    with pytest.raises(HTTPException) as e:
        submit_for_review(db, request_id=other_req.id, actor=qc)
    assert e.value.status_code == 403


def test_changed_footage_or_script_after_the_edit_is_caught_on_a_new_check(studio):
    s = studio
    said = " ".join(LINES) + " tất tay"
    run, req = _flow(s, qc_words=said)  # returned, so it stays a draft we can check again
    assert req.approval_status == "DRAFT"
    (s["source"] / "01.mp4").write_bytes(b"changed")
    item = dict(s["item"], title="Tiêu đề sửa sau khi duyệt")
    (s["plan_dir"] / "2026-12.json").write_text(json.dumps({"items": [item]}, ensure_ascii=False), encoding="utf-8")
    report = check_version(s["db"], run.asset_version_id, recognizer=lambda _w, c: _heard(" ".join(LINES)),
                           reader=lambda _t: [], notify=False)
    items = {i["ma"]: i for i in json.loads(report.items)}
    assert items["G1"]["muc"] == "CHAN" and items["G1"]["bang_chung"]["doi"] == ["01.mp4"]
    assert items["S1"]["muc"] == "CHAN"
    assert report.outcome == "RETURNED"
    assert s["db"].query(QcReport).filter_by(asset_version_id=run.asset_version_id).count() == 2


def test_a_broken_check_leaves_an_error_report_and_a_draft(studio, monkeypatch):
    s = studio
    import app.qc.service as svc

    def boom(*_a, **_k):
        raise RuntimeError("ffprobe hỏng")

    monkeypatch.setattr(svc, "run_checks", boom)
    run, req = _flow(s)
    report = _latest(s, run)
    assert report.outcome == "ERROR" and "ffprobe hỏng" in report.note
    assert req.approval_status == "DRAFT"
    # The Director can still send it.
    director = s["db"].get(User, s["actors"]["director_id"])
    submit_for_review(s["db"], request_id=req.id, actor=director)
    assert s["db"].get(ApprovalRequest, req.id).approval_status == "IN_REVIEW"


def test_qc_account_has_its_own_role(studio):
    db = studio["db"]
    assert qc_user(db).role == UserRole.QC_AGENT.value
    assert db.query(VideoEditRun).count() == 0
    assert script_service.script_hash(studio["item"])
    assert align  # imported for the stand-in recognizer
