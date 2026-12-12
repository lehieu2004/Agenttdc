"""Read the ICO daily indicator prices from the public I-CIP PDF (text extracted by pypdf).

The PDF holds one month: a title "ICO Indicator Prices - December 2026 (I-CIP)", a header
"I-CIP Colombian Milds Other Milds Brazilian Naturals Robustas", then one row per trading day,
e.g. "8-Dec 239.37 337.72 317.39 277.21 135.35". Days not yet published have no numbers.
"""
import re
from datetime import date

from app.market.verification import Candidate

UNIT = "US cent/lb"
COLUMNS = (
    "ico_composite_price",
    "ico_group_colombian_milds",
    "ico_group_other_milds",
    "ico_group_brazilian_naturals",
    "ico_group_robustas",
)
DETAILS = (
    "giá chỉ báo tổng hợp I-CIP",
    "giá chỉ báo nhóm Colombian Milds",
    "giá chỉ báo nhóm Other Milds",
    "giá chỉ báo nhóm Brazilian Naturals (Arabica Brazil)",
    "giá chỉ báo nhóm Robustas",
)
MONTHS = {m: i for i, m in enumerate(
    ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), start=1)}
_TITLE = re.compile(r"ICO Indicator Prices - ([A-Z][a-z]+) (\d{4})")
_HEADER = re.compile(r"I-CIP\s+Colombian\s+Milds\s+Other\s+Milds\s+Brazilian\s+Naturals\s+Robustas")
_ROW = re.compile(r"^\s*(\d{1,2})-([A-Z][a-z]{2})((?:\s+\d+\.\d+){5})\s*$")


def read_icip(text: str, commodity_code: str, metrics: set[str]) -> list[Candidate]:
    """Candidates for the metrics the commodity follows. Empty if the layout is not the expected one."""
    title = _TITLE.search(text)
    if not title or not _HEADER.search(text):
        return []
    year = int(title.group(2))
    candidates = []
    for line in text.splitlines():
        row = _ROW.match(line)
        if not row or row.group(2) not in MONTHS:
            continue
        day = date(year, MONTHS[row.group(2)], int(row.group(1))).isoformat()
        values = row.group(3).split()
        for metric, detail, value in zip(COLUMNS, DETAILS, values):
            if metric not in metrics:
                continue
            candidates.append(
                Candidate(
                    commodity_code=commodity_code,
                    metric=metric,
                    value_text=value,
                    unit=UNIT,
                    period=day,
                    release=day,
                    excerpt=line.strip(),
                    detail=detail,
                    decimal=".",
                )
            )
    return candidates
