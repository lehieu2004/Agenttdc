"""Find the amounts said in a Vietnamese sentence: "bốn nghìn năm trăm đô la một tấn" → 4500 USD.

Only amounts count as figures to check: a number with a unit of money, weight or percent, or a
number of 100 or more. Dates, years, counts ("ba việc") are left out (PRD section 5.3).
"""
import re
import unicodedata
from dataclasses import dataclass

DIGIT = {"không": 0, "một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5,
         "nhăm": 5, "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8, "chín": 9}
NOT_FIRST = {"mốt", "tư", "lăm", "nhăm"}  # only inside a number ("đầu tư" is not a four)
BIG = {"nghìn": 1_000, "ngàn": 1_000, "triệu": 1_000_000, "tỷ": 1_000_000_000, "tỉ": 1_000_000_000}
JOIN = {"mười", "mươi", "trăm", "linh", "lẻ", "rưỡi", "phẩy"} | set(BIG)

UNITS = [  # longest first
    (("đô", "la"), "USD"), (("usd",), "USD"), (("đô",), "USD"), (("đồng",), "VND"), (("vnd",), "VND"),
    (("cent",), "cent"), (("xu",), "cent"), (("tấn",), "tấn"), (("kg",), "kg"), (("ký",), "kg"),
    (("ki", "lô"), "kg"), (("bao",), "bao"), (("phần", "trăm"), "%"), (("%",), "%"),
]
CONTEXT_BEFORE = {"ngày", "tháng", "năm", "thứ", "quý", "tuần", "vụ", "lần", "số", "câu", "bước", "đoạn",
                  "phút", "giây", "giờ", "trang", "mục", "khoản"}
TIME_AFTER = {"năm", "tháng", "ngày", "tuần", "giờ", "phút", "giây", "lần", "người", "nước", "loại", "bước",
              "việc", "cách", "điều", "câu"}

_TOKEN = re.compile(r"\d+(?:[.,]\d+)*|%|[^\W\d_]+", re.UNICODE)


@dataclass
class Amount:
    value: float
    unit: str  # USD, VND, cent, tấn, kg, bao, % or "" (a bare number of 100 or more)
    text: str


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(unicodedata.normalize("NFC", text).lower())


def digits_value(tok: str) -> float:
    """'4.500' → 4500; '1,250,000' → 1250000; '2,5' → 2.5 (Vietnamese decimal comma)."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", tok) or re.fullmatch(r"\d{1,3}(?:,\d{3}){2,}", tok):
        return float(re.sub(r"[.,]", "", tok))
    return float(tok.replace(",", "."))


def _int_words(ws: list[str]) -> float:
    total, group, last, last_big, prev = 0.0, 0.0, None, 0, None
    n = len(ws)
    for k, w in enumerate(ws):
        final = k == n - 1
        if w in DIGIT:
            d = DIGIT[w]
            if final and prev in BIG and last is None:  # "hai nghìn tư" = 2400
                total += d * BIG[prev] / 10
            elif final and prev == "trăm" and last is None:  # "ba trăm tư" = 340
                group += d * 10
            else:
                last = d
        elif w == "mười":
            group += 10
            last = None
        elif w == "mươi":
            group += (last or 0) * 10
            last = None
        elif w == "trăm":
            group += (1 if last is None else last) * 100
            last = None
        elif w in BIG:
            group += last or 0
            last = None
            if total and BIG[w] > last_big:  # "một nghìn tám trăm triệu" = 1.800 triệu
                total = (total + group) * BIG[w]
            else:
                total += (group or 1) * BIG[w]
            group, last_big = 0.0, BIG[w]
        elif w == "rưỡi":
            if prev in BIG:
                total += last_big / 2
            elif prev == "trăm":
                group += 50
            else:
                group += (last or 0) + 0.5
                last = None
        prev = w
    return total + group + (last or 0)


def words_value(ws: list[str]) -> float:
    if "phẩy" in ws:
        i = ws.index("phẩy")
        whole, frac = ws[:i], ws[i + 1:]
        if frac and all(w in DIGIT for w in frac):
            digits = "".join(str(DIGIT[w]) for w in frac)
        else:
            digits = str(int(_int_words(frac))) if frac else "0"
        return _int_words(whole) + float("0." + digits)
    return _int_words(ws)


def amounts(text: str) -> list[Amount]:
    toks = tokens(text)
    out: list[Amount] = []
    i = 0
    while i < len(toks):
        t = toks[i]
        start = i
        if t[0].isdigit():
            value = digits_value(t)
            i += 1
            while i < len(toks) and toks[i] in BIG:  # "4,5 triệu"
                value *= BIG[toks[i]]
                i += 1
        elif (t in DIGIT and t not in NOT_FIRST) or t == "mười":
            j = i + 1
            while j < len(toks) and (toks[j] in DIGIT or toks[j] in JOIN):
                j += 1
            value = words_value(toks[i:j])
            i = j
        else:
            i += 1
            continue
        unit = ""
        for words, name in UNITS:
            if tuple(toks[i:i + len(words)]) == words:
                unit, i = name, i + len(words)
                break
        before = toks[start - 1] if start else ""
        after = toks[i] if i < len(toks) else ""
        if before in CONTEXT_BEFORE or (before == "vụ") or (not unit and after in TIME_AFTER):
            continue
        if not unit and (value < 100 or (value.is_integer() and 1990 <= value <= 2100)):
            continue
        if unit and unit != "%" and value < 10 and not toks[start][0].isdigit():
            continue  # "một tấn", "hai bao": a count in passing, not a figure
        out.append(Amount(value, unit, " ".join(toks[start:i])))
    return out


def same_value(said: float, fact: float) -> bool:
    if fact == 0:
        return said == 0
    return abs(said - fact) / abs(fact) <= 0.005 or abs(said - fact) <= 0.05
