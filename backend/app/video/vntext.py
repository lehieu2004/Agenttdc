"""Vietnamese text in the shape needed to compare what was said with what was written.

The script writes "mười phần trăm", the speech recognizer may hear "10%". Both become the same
tokens: lower case, no punctuation, numbers read out in words, spelling variants unified.
"""
import re
import unicodedata

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]

# Spoken variants that mean the same thing.
VARIANTS = {
    "ngàn": "nghìn",
    "lẻ": "linh",
    "tỉ": "tỷ",
    "mốt": "một",
    "lăm": "năm",
    "nhăm": "năm",
    "tư": "bốn",
    "bẩy": "bảy",
    "%": "phần trăm",
}

NUMBER_WORDS = set(DIGITS) | {"mười", "mươi", "trăm", "nghìn", "ngàn", "triệu", "tỷ", "tỉ", "linh", "lẻ",
                              "mốt", "lăm", "nhăm", "tư", "phẩy", "rưỡi", "phần"}
BIG_NUMBER_WORDS = {"mười", "mươi", "trăm", "nghìn", "ngàn", "triệu", "tỷ", "tỉ", "phần"}

_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
_TOKEN = re.compile(r"\d+(?:[.,]\d+)*|%|[^\W\d_]+", re.UNICODE)


def _three(n: int, full: bool) -> list[str]:
    """Read 0..999. full=True when a higher group came before (so 5 reads 'không trăm linh năm')."""
    hundreds, tens, units = n // 100, n // 10 % 10, n % 10
    out: list[str] = []
    if hundreds or full:
        out += [DIGITS[hundreds], "trăm"]
    if tens == 0:
        if units and (hundreds or full):
            out.append("linh")
        if units:
            out.append(DIGITS[units])
        return out
    if tens == 1:
        out.append("mười")
    else:
        out += [DIGITS[tens], "mươi"]
    if units == 1 and tens > 1:
        out.append("mốt")
    elif units == 5:
        out.append("lăm")
    elif units:
        out.append(DIGITS[units])
    return out


def read_integer(n: int) -> list[str]:
    if n == 0:
        return ["không"]
    groups = []
    while n:
        groups.append(n % 1000)
        n //= 1000
    names = ["", "nghìn", "triệu", "tỷ", "nghìn", "triệu", "tỷ"]
    out: list[str] = []
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if g == 0:
            continue
        out += _three(g, full=bool(out))
        if names[i]:
            out.append(names[i])
    return out


def read_number(text: str) -> list[str]:
    """'1.000' → một nghìn; '2,5' → hai phẩy năm; '10' → mười."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):
        return read_integer(int(text.replace(".", "")))
    parts = re.split(r"[.,]", text)
    out = read_integer(int(parts[0]))
    for frac in parts[1:]:
        out.append("phẩy")
        out += read_integer(int(frac)) if not frac.startswith("0") else [DIGITS[int(d)] for d in frac]
    return out


def normalize_word(word: str) -> list[str]:
    """Tokens one written word stands for ('10%' → ['mười', 'phần', 'trăm']; '—' → [])."""
    word = unicodedata.normalize("NFC", word).lower()
    tokens: list[str] = []
    for piece in _TOKEN.findall(word):
        if piece[0].isdigit():
            tokens += read_number(piece)
        else:
            tokens.append(piece)
    result: list[str] = []
    for t in tokens:
        result += VARIANTS.get(t, t).split()
    return result


def split_words(text: str) -> list[str]:
    """Words as written, punctuation kept on the word, for display."""
    return unicodedata.normalize("NFC", text).split()


def is_number_word(word: str) -> bool:
    return any(c.isdigit() for c in word) or "%" in word


def highlight_flags(words: list[str]) -> list[bool]:
    """Which display words are numbers or amounts (painted yellow in subtitles).

    Digits always. Runs of number words only if they clearly are a number: two words or more, or
    one of mười/trăm/nghìn... A lone 'một' or 'năm' ('one', 'year') stays white.
    """
    flags = [is_number_word(w) for w in words]
    bare = [re.sub(r"[^\w%]", "", unicodedata.normalize("NFC", w).lower()) for w in words]
    i = 0
    while i < len(words):
        if bare[i] in NUMBER_WORDS and bare[i] != "phần":
            j = i
            while j < len(words) and bare[j] in NUMBER_WORDS:
                j += 1
                if words[j - 1][-1] in ",.;:?!":  # a comma ends the number
                    break
            run = bare[i:j]
            if len(run) >= 2 or run[0] in BIG_NUMBER_WORDS:
                for k in range(i, j):
                    flags[k] = True
            i = max(j, i + 1)
        else:
            i += 1
    return flags
