"""The checks of Agent D (PRD section 5). Each returns items; nothing here changes anything.

Item = {"ma", "nhom", "ten", "ket_qua", "muc", "chi_tiet", "bang_chung"}
ket_qua: DAT, CHUA_DAT, CAN_NGUOI_XEM; muc (for CHUA_DAT): CHAN (blocks) or CANH_BAO (warns).
"""
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any

from app.qc import numbers, rules
from app.video import align
from app.video import standard as std

DAT, CHUA_DAT, CAN_NGUOI_XEM = "DAT", "CHUA_DAT", "CAN_NGUOI_XEM"
CHAN, CANH_BAO = "CHAN", "CANH_BAO"
GROUPS = {"K": "Kỹ thuật", "S": "Khớp kịch bản đã duyệt", "N": "Số liệu", "T": "Tuân thủ nội dung tài chính",
          "G": "Cảnh gốc và tệp"}
VOICE_CHANGERS = ("asetrate", "atempo", "rubberband", "pitch", "vibrato", "tremolo", "chorus")
OFF_TOPIC = ("chứng khoán", "cổ phiếu", "giá vàng", "vàng miếng", "tiền số", "tiền điện tử", "tiền ảo", "bitcoin",
             "bất động sản", "nhà đất", "dầu thô", "giá xăng", "quặng sắt", "khí đốt", "ngoại hối", "forex")
STALE_DAYS = {"day": 7, "month": 45, "other": 120}  # PRD N5
LEGAL_SEC = 4.0
MAX_BLACK_START_SEC = 0.3
LONG_MUTE_SEC = 3.0
EXTRA_SPEECH_TOKENS = 5


def item(ma: str, ten: str, ket_qua: str, chi_tiet: str, muc: str = "", bang_chung: Any = None) -> dict:
    return {"ma": ma, "nhom": GROUPS[ma[0]], "ten": ten, "ket_qua": ket_qua,
            "muc": muc if ket_qua == CHUA_DAT else "", "chi_tiet": chi_tiet, "bang_chung": bang_chung or {}}


def verdict(items: list[dict]) -> str:
    if any(i["ket_qua"] == CHUA_DAT and i["muc"] == CHAN for i in items):
        return CHUA_DAT
    counted = [i for i in items if i["ma"] != "K10"]  # K10 always asks for a glance (PRD 5.6)
    if any(i["ket_qua"] != DAT for i in counted):
        return CAN_NGUOI_XEM
    return DAT


def _fmt(sec: float | None) -> str:
    return "?" if sec is None else f"{sec:.1f} giây"


# ---- 5.1 technical -----------------------------------------------------------------------------

def technical(info: dict, loudness: dict, silences: list, long_mutes: list, black_start: float,
              cues: list[dict], overlays: list[dict], metrics: dict) -> list[dict]:
    out = []
    w, h, dur = info.get("width"), info.get("height"), info.get("duration_sec") or 0
    out.append(item("K1", "Khung hình 1080×1920", DAT if (w, h) == (std.WIDTH, std.HEIGHT) else CHUA_DAT,
                    f"Đo được {w}×{h}.", CHAN))
    codec_ok = (info.get("fps") == std.FPS and info.get("video_codec") == "h264"
                and info.get("audio_codec") == "aac" and info.get("audio_rate") == 48000)
    out.append(item("K2", "Số hình, mã hóa", DAT if codec_ok else CHUA_DAT,
                    f"{info.get('fps')} hình/giây, hình {info.get('video_codec')}, tiếng {info.get('audio_codec')} "
                    f"{info.get('audio_rate')} Hz.", CANH_BAO))
    out.append(item("K3", "Dài trên 60 giây", DAT if dur > std.MIN_DURATION_SEC else CHUA_DAT,
                    f"Dài {_fmt(dur)}.", CHAN))
    lo, hi = std.TARGET_DURATION_SEC
    in_target = lo <= dur <= hi and dur <= std.MAX_DURATION_SEC
    out.append(item("K4", "Thời lượng mục tiêu 75–95 giây", DAT if in_target else CHUA_DAT,
                    f"Dài {_fmt(dur)}" + ("; quá 3 phút." if dur > std.MAX_DURATION_SEC else "."), CANH_BAO))
    has_audio = bool(info.get("audio_codec"))
    out.append(item("K5", "Có tiếng, không câm quá 3 giây", DAT if has_audio and not long_mutes else CHUA_DAT,
                    "Không có luồng tiếng." if not has_audio else
                    (f"Có {len(long_mutes)} đoạn câm từ 3 giây trở lên." if long_mutes else "Có tiếng suốt video."),
                    CHAN, {"doan_cam": long_mutes}))
    lufs, peak = loudness.get("loudness_lufs"), loudness.get("true_peak_db")
    loud_ok = (lufs is not None and abs(lufs - std.LOUDNESS_LUFS) <= std.LOUDNESS_TOLERANCE
               and (peak is None or peak <= std.TRUE_PEAK_DB))
    out.append(item("K6", "Độ to −14 ± 1 LUFS, đỉnh ≤ −1 dB", DAT if loud_ok else CHUA_DAT,
                    f"Độ to {lufs} LUFS, đỉnh {peak} dB.", CANH_BAO))
    out.append(item("K7", "Không khoảng lặng giữa câu dài hơn 0,8 giây", DAT if not silences else CHUA_DAT,
                    f"Còn {len(silences)} khoảng lặng." if silences else "Không còn khoảng lặng dài.",
                    CANH_BAO, {"khoang_lang": silences}))
    out.append(_subtitles_readable(cues, metrics))
    first_big = min((o["start"] for o in overlays if o.get("kind") == "BIG"), default=None)
    opening_ok = first_big is not None and first_big <= 3.0 and black_start <= MAX_BLACK_START_SEC
    out.append(item("K9", "Chữ lớn trong 3 giây đầu, không màn đen", DAT if opening_ok else CHUA_DAT,
                    f"Chữ lớn đầu tiên ở {_fmt(first_big)}; màn đen đầu video {_fmt(black_start)}.", CANH_BAO))
    out.append(item("K10", "Phụ đề rõ trên cảnh quay thật", CAN_NGUOI_XEM,
                    "Máy không chấm được độ rõ của chữ trên nền cảnh quay. Anh/chị nhìn lướt cả video."))
    return out


def _rows(text: str, max_chars: int) -> int:
    rows, cur = 0, ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > max_chars:
            rows, cur = rows + 1, w
        else:
            cur = f"{cur} {w}".strip()
    return rows + (1 if cur else 0)


def _subtitles_readable(cues: list[dict], metrics: dict) -> dict:
    bad = []
    for c in cues:
        length = c["end"] - c["start"]
        if _rows(c["text"], std.SUB_MAX_CHARS) > std.SUB_MAX_LINES or not (
                std.SUB_MIN_SEC - 0.05 <= length <= std.SUB_MAX_SEC + 0.05):
            bad.append({"giay": round(c["start"], 1), "chu": c["text"], "dai": round(length, 2)})
    size = metrics.get("subtitle_size") or 0
    bottom = metrics.get("subtitle_bottom_px") or 0
    problems = []
    if bad:
        problems.append(f"{len(bad)} khung phụ đề quá 2 dòng × 30 ký tự hoặc hiện ngoài 0,8–5 giây")
    if size < 64:
        problems.append(f"cỡ chữ {size} nhỏ hơn 64")
    if bottom < 360:  # bottom 360 px belong to TikTok's buttons (standard, section 6)
        problems.append(f"phụ đề cách đáy {bottom} điểm ảnh, lấn vùng nút TikTok")
    if not cues:
        problems.append("không có phụ đề")
    return item("K8", "Phụ đề đọc được", CHUA_DAT if problems else DAT,
                ("; ".join(problems) + ".") if problems else f"{len(cues)} khung phụ đề đúng chuẩn, cỡ {size}.",
                CANH_BAO, {"khung_loi": bad[:20]})


# ---- 5.2 script --------------------------------------------------------------------------------

def _words(text: str) -> list[str]:
    return rules.plain(text).split()


def script_match(script_ok: tuple[bool, str], item_: dict, cues: list[dict], overlays: list[dict],
                 heard_words: list[align.HeardWord] | None, disclaimer: str) -> list[dict]:
    out = [item("S1", "Kịch bản còn đúng bản đã duyệt", DAT if script_ok[0] else CHUA_DAT, script_ok[1], CHAN)]
    lines = item_["script"]["lines"]
    script_words = [w for ln in lines for w in _words(ln.get("say", ""))]
    cue_words = [w for c in cues for w in _words(c["text"])]
    sm = SequenceMatcher(None, script_words, cue_words, autojunk=False)
    added, matched = [], 0
    for tag, a1, a2, b1, b2 in sm.get_opcodes():
        if tag == "equal":
            matched += a2 - a1
        elif tag in ("insert", "replace"):
            added.append(" ".join(cue_words[b1:b2]))
    out.append(item("S2", "Phụ đề không thêm chữ ngoài kịch bản", CHUA_DAT if added else DAT,
                    ("Phụ đề có chữ không có trong kịch bản: " + "; ".join(f'"{a}"' for a in added[:5]) + ".")
                    if added else "100% chữ phụ đề có trong kịch bản, đúng thứ tự.", CHAN, {"chu_them": added[:20]}))
    ratio = matched / len(script_words) if script_words else 0.0
    cue_text = " " + " ".join(cue_words) + " "
    missing_lines = []
    for n, ln in enumerate(lines, start=1):
        ws = _words(ln.get("say", ""))
        if ws:
            sm_line = SequenceMatcher(None, ws, cue_words, autojunk=False)
            if sum(b.size for b in sm_line.get_matching_blocks()) / len(ws) < 0.5 and " ".join(ws) not in cue_text:
                missing_lines.append(n)
    ok = ratio >= 0.98 and not missing_lines
    out.append(item("S3", "Phụ đề không bớt ý", DAT if ok else CHUA_DAT,
                    f"Phụ đề có {ratio:.0%} tiếng của kịch bản"
                    + (f"; thiếu câu số {', '.join(map(str, missing_lines))}." if missing_lines else "."),
                    CHAN, {"ty_le": round(ratio, 3), "cau_thieu": missing_lines}))
    out += _speech(item_, heard_words)
    out.append(_overlays_from_script(item_, overlays, disclaimer))
    return out


def _speech(item_: dict, heard_words: list[align.HeardWord] | None) -> list[dict]:
    if heard_words is None:
        why = "Không nghe lại được lời nói trong video (máy nhận dạng giọng nói chưa chạy được)."
        return [item("S4", "Lời nói khớp kịch bản", CAN_NGUOI_XEM, why + " Anh/chị nghe lại cả video."),
                item("S5", "Không nói thêm ý ngoài kịch bản", CAN_NGUOI_XEM, why)]
    lines = align.script_lines(item_)
    heard = align.heard_tokens(heard_words)
    takes = align.choose_takes(lines, heard)
    ratio = align.match_ratio(lines, takes)
    weak = sorted(n for n, t in takes.items() if t.coverage < std.MATCH_OK)
    missing = [ln.index for ln in lines if ln.index not in takes]
    if ratio >= 0.90:
        s4 = item("S4", "Lời nói khớp kịch bản", DAT, f"Lời nói khớp {ratio:.0%} kịch bản.")
    elif ratio >= std.MATCH_MIN:
        s4 = item("S4", "Lời nói khớp kịch bản", CAN_NGUOI_XEM,
                  f"Lời nói khớp {ratio:.0%} kịch bản (dưới 90%). Câu lệch: {', '.join(map(str, weak + missing))}.",
                  bang_chung={"ty_le": round(ratio, 3), "cau_lech": weak, "cau_thieu": missing})
    else:
        s4 = item("S4", "Lời nói khớp kịch bản", CHUA_DAT, f"Lời nói chỉ khớp {ratio:.0%} kịch bản (cần ít nhất {std.MATCH_MIN:.0%}).",
                  CHAN, {"ty_le": round(ratio, 3)})
    s4["bang_chung"].setdefault("ty_le", round(ratio, 3))
    covered = set()
    for t in takes.values():
        covered.update(range(t.first, t.last + 1))
    extras, run = [], []
    for k, tok in enumerate(heard):
        if k in covered:
            if len(run) >= EXTRA_SPEECH_TOKENS:
                extras.append(run)
            run = []
        else:
            run.append(tok)
    if len(run) >= EXTRA_SPEECH_TOKENS:
        extras.append(run)
    found = [{"giay": round(r[0].start, 1), "chu_may_nghe": " ".join(t.token for t in r)} for r in extras]
    s5 = item("S5", "Không nói thêm ý ngoài kịch bản", CAN_NGUOI_XEM if found else DAT,
              (f"Có {len(found)} đoạn lời nói không khớp câu kịch bản nào (máy nghe có thể sai). Anh/chị nghe ở: "
               + ", ".join(f"{f['giay']} giây" for f in found[:8]) + ".") if found
              else "Không có đoạn nói thêm ngoài kịch bản.", bang_chung={"doan": found[:20]})
    return [s4, s5]


def _overlays_from_script(item_: dict, overlays: list[dict], disclaimer: str) -> dict:
    allowed = {rules.plain(item_.get("title", ""))}
    for ln in item_["script"]["lines"]:
        big, note = align.parse_show(ln.get("show", ""))
        allowed.update(rules.plain(x) for x in (big, note) if x)
    if disclaimer:
        allowed.add(rules.plain(disclaimer))
    strange = [o["text"] for o in overlays if rules.plain(o.get("text", "")) not in allowed]
    return item("S6", "Chữ trên hình lấy đúng từ kịch bản đã duyệt", CHUA_DAT if strange else DAT,
                ("Có chữ trên hình không có trong kịch bản: " + "; ".join(f'"{s}"' for s in strange[:5]) + ".")
                if strange else f"{len(overlays)} chữ trên hình đều lấy từ kịch bản.", CHAN, {"chu_la": strange})


# ---- 5.3 figures -------------------------------------------------------------------------------

def _period_kind(period: str) -> str:
    if len(period) == 10 and period[4] == "-" and period[7] == "-":
        return "day"
    if len(period) == 7 and period[4] == "-":
        return "month"
    return "other"


def _dates_in(text: str) -> list[tuple[int | None, int]]:
    """(day, month) said in a line: 'ngày 12 tháng 12', 'ngày mười hai tháng mười hai', 'tháng mười một'."""
    toks = numbers.tokens(text)
    out = []
    for k, t in enumerate(toks):
        if t != "tháng":
            continue
        j = k + 1
        ws = []
        while j < len(toks) and len(ws) < 2 and (toks[j][0].isdigit() or toks[j] in numbers.DIGIT or toks[j] == "mười"):
            ws.append(toks[j])
            j += 1
        if not ws:
            continue
        month = int(numbers.digits_value(ws[0])) if ws[0][0].isdigit() else int(numbers.words_value(ws))
        day = None
        for back in (1, 2):
            if k - back - 1 >= 0 and toks[k - back - 1] == "ngày":
                dws = toks[k - back:k]
                try:
                    day = int(numbers.digits_value(dws[0])) if dws[0][0].isdigit() else int(numbers.words_value(dws))
                except (ValueError, IndexError):
                    day = None
                break
        if 1 <= month <= 12:
            out.append((day, month))
    return out


def figures(item_: dict, facts: dict[str, dict], today: datetime) -> list[dict]:
    """facts: short id → {"value", "unit", "period", "status", "terms", "published_at", "citation"} (or missing)."""
    sources = [s for s in item_.get("sources") or [] if isinstance(s, dict)]
    cited = [str(s["fact_id"])[:8] for s in sources if s.get("fact_id")]
    unverified = [s for s in sources if s.get("chưa qua kho")]
    lines = item_["script"]["lines"]
    unsourced, matched, wrong_date = [], {}, []
    for n, ln in enumerate(lines, start=1):
        say, show = ln.get("say", ""), ln.get("show", "")
        example = "ví dụ" in rules.plain(say) or "ví dụ minh họa" in rules.plain(show)
        for a in numbers.amounts(say) + numbers.amounts(align.parse_show(show)[0] or ""):
            hit = next((fid for fid in cited if fid in facts and facts[fid].get("value") is not None
                        and numbers.same_value(a.value, float(facts[fid]["value"]))), None)
            if hit:
                matched.setdefault(hit, []).append({"cau": n, "so": a.text})
                period = facts[hit].get("period", "")
                for day, month in _dates_in(say):
                    if _period_kind(period) in ("day", "month") and int(period[5:7]) != month or (
                            day and _period_kind(period) == "day" and int(period[8:10]) != day):
                        wrong_date.append({"cau": n, "so": a.text, "ky_du_kien": period})
            elif not example:
                unsourced.append({"cau": n, "so": a.text})
    out = [item("N1", "Mỗi con số có nguồn trong kịch bản", CAN_NGUOI_XEM if unsourced else DAT,
                ("Có con số chưa gắn được với nguồn nào (có thể là số tính ra hoặc ví dụ): "
                 + "; ".join(f"câu {u['cau']}: {u['so']}" for u in unsourced[:6]) + ".") if unsourced
                else "Mọi con số đều khớp dữ kiện đã dẫn, hoặc là ví dụ minh họa.", bang_chung={"so": unsourced})]
    gone = [f for f in cited if f not in facts or facts[f].get("status") not in ("VERIFIED", "APPROVED")]
    out.append(item("N2", "Dữ kiện còn trong kho đã xác minh", CHUA_DAT if gone else DAT,
                    ("Dữ kiện không còn ở trạng thái đã xác minh: "
                     + ", ".join(f"{f} ({facts.get(f, {}).get('status', 'không có trong kho')})" for f in gone) + ".")
                    if gone else (f"{len(cited)} dữ kiện còn hiệu lực." if cited else "Kịch bản không dẫn dữ kiện nào."),
                    CHAN, {"du_kien": gone}))
    private = [f for f in cited if f in facts and facts[f].get("terms") != "DUOC_DANG_CONG_KHAI"]
    out.append(item("N3", "Không dùng số chỉ dùng nội bộ hay giá cần giấy phép", CHUA_DAT if private else DAT,
                    ("Nguồn chưa được phép đăng công khai: "
                     + ", ".join(f"{f} ({facts[f].get('citation', '')})" for f in private) + ".") if private
                    else "Mọi nguồn được phép đăng công khai.", CHAN, {"du_kien": private}))
    out.append(item("N4", "Đúng ngày, đúng kỳ", CHUA_DAT if wrong_date else DAT,
                    ("Ngày nói trong câu khác kỳ của dữ kiện: "
                     + "; ".join(f"câu {w['cau']} ({w['so']}, kỳ {w['ky_du_kien']})" for w in wrong_date) + ".")
                    if wrong_date else "Ngày, kỳ nói trong câu khớp dữ kiện (hoặc câu không nói ngày).",
                    CHAN, {"sai_ngay": wrong_date}))
    stale = []
    for f in cited:
        fact = facts.get(f)
        if not fact or not fact.get("published_at"):
            continue
        published = fact["published_at"]
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        age = (today - published).days
        limit = STALE_DAYS[_period_kind(fact.get("period", ""))]
        if age > limit:
            stale.append({"du_kien": f, "tuoi_ngay": age, "han": limit})
    out.append(item("N5", "Số không quá cũ", CHUA_DAT if stale else DAT,
                    ("Số đã cũ: " + "; ".join(f"{s['du_kien']} công bố {s['tuoi_ngay']} ngày trước (hạn {s['han']})"
                                              for s in stale) + ".") if stale else "Không có số quá hạn.",
                    CANH_BAO, {"so_cu": stale}))
    out.append(item("N6", "Không có số chưa qua kho", CAN_NGUOI_XEM if unverified else DAT,
                    ("Có số lấy từ web, chưa qua kho đã xác minh: "
                     + "; ".join(str(s.get("source", "")) for s in unverified) + ".") if unverified
                    else "Không có số chưa qua kho.", bang_chung={"nguon": unverified}))
    return out


# ---- 5.4 compliance ----------------------------------------------------------------------------

def compliance(r: rules.Rules, places: dict[str, list[tuple[float | None, str]]], overlays: list[dict],
               duration: float, claude_flags: list[dict] | None, claude_note: str) -> list[dict]:
    """places: where to look → [(second or None, text)], e.g. {"lời thoại": [...], "lời nói thật": [...]}."""
    out = []
    banned, banned_loose = [], []
    review = []
    off = []
    for where, texts in places.items():
        for sec, text in texts:
            for p in r.banned:
                how = rules.find(p, text)
                if how == "exact":
                    banned.append({"cau": p, "o": where, "giay": sec, "trong": text[:160]})
                elif how == "no_accents":
                    banned_loose.append({"cau": p, "o": where, "giay": sec, "trong": text[:160]})
            for p in r.review:
                if rules.find(p, text) == "exact":
                    review.append({"cau": p, "o": where, "giay": sec, "trong": text[:160]})
            for p in OFF_TOPIC:
                if rules.find(p, text) == "exact":
                    off.append({"cau": p, "o": where, "giay": sec, "trong": text[:160]})

    def where_txt(hits: list[dict]) -> str:
        return "; ".join(f'"{h["cau"]}" ở {h["o"]}' + (f" ({h['giay']:.1f} giây)" if h["giay"] is not None else "")
                         for h in hits[:6])

    if not r.banned:
        out.append(item("T1", "Không có câu cấm", CHUA_DAT, "Không đọc được danh sách câu cấm trong sổ tay.", CHAN))
    elif banned:
        out.append(item("T1", "Không có câu cấm", CHUA_DAT, "Có câu cấm: " + where_txt(banned) + ".", CHAN,
                        {"cau": banned}))
    elif banned_loose:
        out.append(item("T1", "Không có câu cấm", CAN_NGUOI_XEM,
                        "Có chữ giống câu cấm nếu bỏ dấu (có thể chỉ trùng chữ): " + where_txt(banned_loose) + ".",
                        bang_chung={"cau": banned_loose}))
    else:
        out.append(item("T1", "Không có câu cấm", DAT, f"Đã dò {len(r.banned)} câu cấm ở {len(places)} chỗ."))
    out.append(item("T2", "Câu cần người xem", CAN_NGUOI_XEM if review else DAT,
                    ("Có câu cần đọc trong ngữ cảnh: " + where_txt(review) + ".") if review
                    else "Không có câu nào trong danh sách cần người xem.", bang_chung={"cau": review}))
    legal = [o for o in overlays if o.get("kind") == "LEGAL"]
    exact = [o for o in legal if rules.plain(o.get("text", "")) == rules.plain(r.disclaimer)]
    ok = bool(r.disclaimer) and any(o["start"] <= duration - LEGAL_SEC + 0.15 and o["end"] >= duration - 0.15
                                    for o in exact)
    detail = ("Chưa có câu lưu ý trong sổ tay." if not r.disclaimer else
              "Không có câu lưu ý cuối video." if not legal else
              "Câu lưu ý không đúng nguyên văn sổ tay." if not exact else
              "Câu lưu ý đúng nguyên văn, hiện 4 giây cuối." if ok else
              f"Câu lưu ý không phủ đủ 4 giây cuối (hiện {exact[0]['start']:.1f}–{exact[0]['end']:.1f} giây, "
              f"video dài {duration:.1f} giây).")
    out.append(item("T3", "Câu lưu ý cuối video", DAT if ok else CHUA_DAT, detail, CHAN))
    out.append(item("T4", "Đúng phạm vi chủ đề", CAN_NGUOI_XEM if off else DAT,
                    ("Có nhắc chủ đề ngoài phạm vi: " + where_txt(off) + ".") if off
                    else "Không thấy chủ đề ngoài cà phê và nguyên liệu công nghiệp.", bang_chung={"cau": off}))
    if claude_flags is None:
        out.append(item("T5", "Câu lấp lửng (Claude đọc)", CAN_NGUOI_XEM,
                        f"Claude chưa đọc được ({claude_note}). Anh/chị tự đọc các câu nhận định về giá."))
    elif claude_flags:
        out.append(item("T5", "Câu lấp lửng (Claude đọc)", CAN_NGUOI_XEM,
                        "Claude thấy câu nên xem lại: " + "; ".join(f'"{f["cau"]}" ({f["ly_do"]})'
                                                                   for f in claude_flags[:6]) + ".",
                        bang_chung={"cau": claude_flags}))
    else:
        out.append(item("T5", "Câu lấp lửng (Claude đọc)", DAT, "Claude không thấy câu nào nghe như khuyên mua bán, "
                        "hứa lãi hay khẳng định giá."))
    return out


# ---- 5.5 footage and file ----------------------------------------------------------------------

def footage(recorded: dict[str, str], now: dict[str, str] | None, voice_chain: str) -> list[dict]:
    if now is None:
        g1 = item("G1", "Cảnh gốc không bị sửa", CHUA_DAT, "Không còn thư mục cảnh gốc.", CHAN)
    else:
        changed = sorted(k for k in recorded if recorded[k] != now.get(k))
        extra = sorted(set(now) - set(recorded))
        g1 = item("G1", "Cảnh gốc không bị sửa", CHUA_DAT if changed or extra else DAT,
                  (f"Tệp đã đổi hoặc mất: {', '.join(changed)}. " if changed else "")
                  + (f"Tệp lạ thêm vào: {', '.join(extra)}." if extra else "")
                  if changed or extra else f"Mã băm {len(recorded)} tệp cảnh gốc giống hệt lúc dựng.",
                  CHAN, {"doi": changed, "them": extra})
    found = [f for f in VOICE_CHANGERS if f in (voice_chain or "")]
    g2 = item("G2", "Không đổi giọng", CHUA_DAT if found else DAT,
              ("Chuỗi lọc tiếng có bộ lọc đổi giọng: " + ", ".join(found) + ".") if found
              else "Chuỗi lọc tiếng chỉ làm sạch, không đổi cao độ hay tốc độ.", CHAN, {"chuoi_loc": voice_chain})
    return [g1, g2]


def file_seal(sha_checked: str) -> dict:
    return item("G3", "Tệp đã kiểm là tệp Director sẽ xem", DAT,
                f"Mã băm tệp đã kiểm {sha_checked[:12]}…; bộ máy duyệt đối chiếu lại khi niêm phong.")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
