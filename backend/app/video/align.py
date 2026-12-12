"""Match what the Director said to the approved script, and plan the cut.

Input: words heard by the speech recognizer, with times, for each clip in filming order.
Output: which take of each script line to keep, the pieces of each clip to keep, and when each
script word is spoken in the finished video. Subtitle text always comes from the script.
"""
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from app.video import standard as std
from app.video.vntext import highlight_flags, normalize_word, split_words


@dataclass
class HeardWord:
    """One word from the recognizer."""

    text: str
    clip: int
    start: float
    end: float


@dataclass
class Token:
    token: str
    clip: int
    start: float
    end: float


@dataclass
class Take:
    line: int
    first: int  # index in the heard token stream
    last: int
    coverage: float
    matches: dict[int, int]  # script token index → heard token index


@dataclass
class Segment:
    clip: int
    start: float
    end: float
    out_start: float = 0.0

    @property
    def length(self) -> float:
        return self.end - self.start


@dataclass
class ScriptLine:
    index: int  # 1-based, as the Director counts
    say: str
    show: str
    words: list[str] = field(default_factory=list)  # as written
    tokens: list[str] = field(default_factory=list)
    token_word: list[int] = field(default_factory=list)  # token → word index


def script_lines(item: dict) -> list[ScriptLine]:
    lines = []
    for i, raw in enumerate(item["script"]["lines"], start=1):
        line = ScriptLine(index=i, say=raw.get("say", "").strip(), show=raw.get("show", "").strip())
        line.words = split_words(line.say)
        for wi, w in enumerate(line.words):
            for t in normalize_word(w):
                line.tokens.append(t)
                line.token_word.append(wi)
        lines.append(line)
    return lines


def heard_tokens(words: list[HeardWord]) -> list[Token]:
    """Split recognizer words into tokens; a word read as several tokens shares its time evenly."""
    out: list[Token] = []
    for w in words:
        toks = normalize_word(w.text)
        if not toks:
            continue
        step = (w.end - w.start) / len(toks)
        for k, t in enumerate(toks):
            out.append(Token(t, w.clip, w.start + k * step, w.start + (k + 1) * step))
    return out


def _candidates(line: ScriptLine, heard: list[Token], min_coverage: float = 0.5) -> list[Take]:
    n = len(line.tokens)
    if n == 0:
        return []
    anchors = set(line.tokens[:3])
    stream = [t.token for t in heard]
    found: list[Take] = []
    for s, tok in enumerate(stream):
        if tok not in anchors:
            continue
        window = stream[s: s + int(n * 1.4) + 4]
        sm = SequenceMatcher(None, line.tokens, window, autojunk=False)
        matches = {}
        for a, b, size in sm.get_matching_blocks():
            for k in range(size):
                matches[a + k] = s + b + k
        if not matches:
            continue
        coverage = len(matches) / n
        if coverage < min_coverage:
            continue
        found.append(Take(line.index, min(matches.values()), max(matches.values()), coverage, matches))
    # Windows starting a word apart find the same take: keep the best of each overlapping group.
    found.sort(key=lambda t: (t.first, -t.coverage))
    kept: list[Take] = []
    for t in found:
        if kept and t.first <= kept[-1].last:
            if t.coverage > kept[-1].coverage:
                kept[-1] = t
            continue
        kept.append(t)
    return kept


def choose_takes(lines: list[ScriptLine], heard: list[Token]) -> dict[int, Take]:
    """One take per line, in script order, as complete as possible; of equal takes, the last one.

    A line said twice because of a stumble: the later, complete take wins. Lines nobody said are
    left out (and reported).
    """
    cands = [_candidates(line, heard) for line in lines]
    # best[(i, c)] = (score, previous key)
    best: dict[tuple[int, int], tuple[float, tuple[int, int] | None]] = {}
    for i, cs in enumerate(cands):
        for ci, c in enumerate(cs):
            score_here = c.coverage + c.first * 1e-6
            prev_best: tuple[float, tuple[int, int] | None] = (0.0, None)
            for (j, cj), (score, _) in best.items():
                if j < i and cands[j][cj].last < c.first and score > prev_best[0]:
                    prev_best = (score, (j, cj))
            best[(i, ci)] = (score_here + prev_best[0], prev_best[1])
    if not best:
        return {}
    key: tuple[int, int] | None = max(best, key=lambda k: best[k][0])
    chosen: dict[int, Take] = {}
    while key is not None:
        i, ci = key
        chosen[lines[i].index] = cands[i][ci]
        key = best[key][1]
    return chosen


def match_ratio(lines: list[ScriptLine], takes: dict[int, Take]) -> float:
    total = sum(len(l.tokens) for l in lines)
    matched = sum(len(takes[l.index].matches) for l in lines if l.index in takes)
    return matched / total if total else 0.0


def plan_segments(
    takes: dict[int, Take],
    heard: list[Token],
    clip_lengths: list[float],
    kept_pause: float = std.KEPT_PAUSE_SEC,
    drop: list[tuple[int, float, float]] | None = None,
) -> list[Segment]:
    """Pieces of each clip to keep, in order, with long pauses shortened.

    drop: (clip, start, end) ranges the Director asked to remove.
    """
    drop = drop or []
    pieces: list[Segment] = []
    for line_no in sorted(takes, key=lambda n: takes[n].first):
        take = takes[line_no]
        words = [w for w in heard[take.first: take.last + 1]
                 if not any(c == w.clip and s <= (w.start + w.end) / 2 <= e for c, s, e in drop)]
        if not words:
            continue
        half = kept_pause / 2
        cur = Segment(words[0].clip, words[0].start - std.HEAD_PAD_SEC, words[0].end)
        for prev, w in zip(words, words[1:]):
            if w.clip != prev.clip or w.start - prev.end > std.MAX_PAUSE_SEC:
                cur.end = prev.end + (std.TAIL_PAD_SEC if w.clip != prev.clip else half)
                pieces.append(cur)
                head = std.HEAD_PAD_SEC if w.clip != prev.clip else half
                cur = Segment(w.clip, w.start - head, w.end)
            else:
                cur.end = w.end
        cur.end += std.TAIL_PAD_SEC
        pieces.append(cur)

    # Keep inside the clip, and never play the same moment twice.
    out: list[Segment] = []
    for p in pieces:
        p.start = max(0.0, p.start)
        p.end = min(clip_lengths[p.clip], p.end)
        if out and out[-1].clip == p.clip and p.start < out[-1].end:
            if p.start >= out[-1].start:
                p.start = out[-1].end
        if p.end - p.start >= 0.05:
            out.append(p)
    t = 0.0
    for p in out:
        p.out_start = t
        t += p.length
    return out


def to_output_time(segments: list[Segment], clip: int, t: float) -> float | None:
    for s in segments:
        if s.clip == clip and s.start - 1e-6 <= t <= s.end + 1e-6:
            return s.out_start + (t - s.start)
    return None


def output_to_source(segments: list[Segment], t: float) -> tuple[int, float] | None:
    for s in segments:
        if s.out_start <= t <= s.out_start + s.length:
            return s.clip, s.start + (t - s.out_start)
    return None


def drop_ranges_to_source(
    previous_segments: list[Segment], ranges: list[tuple[float, float]]
) -> list[tuple[int, float, float]]:
    """Seconds the Director marked in the previous version → (clip, start, end) in the footage."""
    out = []
    for a, b in ranges:
        for s in previous_segments:
            lo, hi = max(a, s.out_start), min(b, s.out_start + s.length)
            if lo < hi:
                out.append((s.clip, s.start + lo - s.out_start, s.start + hi - s.out_start))
    return out


@dataclass
class TimedWord:
    text: str
    start: float
    end: float
    highlight: bool
    line: int


def timed_script_words(
    lines: list[ScriptLine], takes: dict[int, Take], heard: list[Token], segments: list[Segment]
) -> list[TimedWord]:
    """Every script word of every kept line with its time in the finished video."""
    result: list[TimedWord] = []
    for line in lines:
        take = takes.get(line.index)
        if take is None or not line.words:
            continue
        starts: list[float | None] = [None] * len(line.words)
        ends: list[float | None] = [None] * len(line.words)
        for ti, hi in take.matches.items():
            h = heard[hi]
            s = to_output_time(segments, h.clip, h.start)
            e = to_output_time(segments, h.clip, h.end)
            if s is None or e is None:
                continue
            wi = line.token_word[ti]
            starts[wi] = s if starts[wi] is None else min(starts[wi], s)
            ends[wi] = e if ends[wi] is None else max(ends[wi], e)
        known = [i for i, s in enumerate(starts) if s is not None]
        if not known:
            continue
        # Words the recognizer missed: share the time between the nearest known words.
        for i in range(len(line.words)):
            if starts[i] is not None:
                continue
            before = max((k for k in known if k < i), default=None)
            after = min((k for k in known if k > i), default=None)
            if before is None:
                starts[i] = ends[i] = starts[after]
            elif after is None:
                starts[i] = ends[i] = ends[before]
            else:
                span = (starts[after] - ends[before]) / (after - before)
                starts[i] = ends[before] + span * (i - before - 1)
                ends[i] = starts[i] + span
        flags = highlight_flags(line.words)
        for i, w in enumerate(line.words):
            result.append(TimedWord(w, starts[i], max(ends[i], starts[i]), flags[i], line.index))
    return result


@dataclass
class Cue:
    start: float
    end: float
    rows: list[list[TimedWord]]

    @property
    def text(self) -> str:
        return " ".join(w.text for row in self.rows for w in row)


def _rows(words: list[TimedWord], max_chars: int) -> list[list[TimedWord]]:
    text_len = len(" ".join(w.text for w in words))
    if text_len <= max_chars:
        return [words]
    best, best_cost = 1, None
    for k in range(1, len(words)):
        a = len(" ".join(w.text for w in words[:k]))
        b = len(" ".join(w.text for w in words[k:]))
        cost = max(a, b) + (0 if words[k - 1].text[-1] in ",.;:?!" else 3)
        if best_cost is None or cost < best_cost:
            best, best_cost = k, cost
    return [words[:best], words[best:]]


def build_cues(words: list[TimedWord], max_chars: int = std.SUB_MAX_CHARS) -> list[Cue]:
    """Group words into subtitle frames: at most 2 rows of 30 characters, broken at punctuation."""
    limit = max_chars * std.SUB_MAX_LINES
    groups: list[list[TimedWord]] = []
    cur: list[TimedWord] = []
    for w in words:
        if cur and (w.line != cur[-1].line
                    or len(" ".join(x.text for x in cur + [w])) > limit
                    or w.end - cur[0].start > std.SUB_MAX_SEC):
            groups.append(cur)
            cur = []
        cur.append(w)
        joined = " ".join(x.text for x in cur)
        if w.text[-1] in ".?!;" or (w.text[-1] in ",:" and len(joined) >= max_chars // 2):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)

    cues = []
    for g in groups:
        rows = _rows(g, max_chars)
        if any(len(" ".join(w.text for w in r)) > max_chars for r in rows) and len(g) > 1:
            mid = len(g) // 2  # still too long: split into two frames
            cues += [Cue(g[0].start, g[mid - 1].end, _rows(g[:mid], max_chars)),
                     Cue(g[mid].start, g[-1].end, _rows(g[mid:], max_chars))]
        else:
            cues.append(Cue(g[0].start, g[-1].end, rows))
    for a, b in zip(cues, cues[1:]):
        a.end = min(max(a.end, a.start + std.SUB_MIN_SEC), b.start)
    if cues:
        cues[-1].end = max(cues[-1].end, cues[-1].start + std.SUB_MIN_SEC)
    return cues


_BIG = re.compile(r"Chữ lớn\s*:\s*(.+?)(?=\s*(?:Ghi chữ\s*:|$))", re.IGNORECASE | re.DOTALL)
_NOTE = re.compile(r"Ghi chữ\s*:\s*(.+?)\s*$", re.IGNORECASE | re.DOTALL)
def _mostly_capitals(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 2 and sum(c.isupper() for c in letters) / len(letters) >= 0.8


def parse_show(show: str) -> tuple[str | None, str | None]:
    """Big text and small note from a script line's 'show' column.

    'Chữ lớn: X' is big text. Without it, a part written in capitals after a colon
    ('Hình món hàng: GIÁ 100 – VỐN 80 = LÃI 20') is used as big text.
    """
    note_m = _NOTE.search(show)
    note = note_m.group(1).strip().rstrip(".") if note_m else None
    body = show[: note_m.start()] if note_m else show
    big_m = _BIG.search(body)
    if big_m:
        return big_m.group(1).strip().rstrip("."), note
    for sentence in re.split(r"\.\s+", body.strip()):
        if ":" in sentence:
            after = sentence.rsplit(":", 1)[1].strip().rstrip(".")
            if _mostly_capitals(after):
                return after, note
    return None, note
