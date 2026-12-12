"""Read Vietnam Customs preliminary export tables (PDF, text extracted by pypdf).

Two kinds of table, both "Sơ bộ" (preliminary):
- half-month (biểu 013.K/BCB-TC, "Kỳ 1 tháng 3 năm 2026"). pypdf puts a row as
  "2.188.092.594 462.476 430.584.329Tấn 4 Cà phê 94.560":
  cumulative value, cumulative volume, period value, unit, row number, name, period volume.
- monthly (biểu 015.T/BCB-TC, "Tháng 4 năm 2026"), row
  "4 Cà phê Tấn 189.894 822.538.422 782.017 3.578.105.898-15,2 ...":
  month volume, month value, cumulative volume, cumulative value, then percentages.

Customs has no machine-readable index, so files are found by trying the names Customs uses,
under a folder named after the upload day: .../TONG_CUC/2026/3/18/2026-T3K1-1X(VN-SB).pdf.
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.market.verification import Candidate

BASE_URL = "https://files.customs.gov.vn/CustomsCMS/TONG_CUC"
NUM = r"\d{1,3}(?:\.\d{3})*"
_PERIOD_HALF = re.compile(r"Kỳ ([12]) tháng (\d{1,2}) năm (\d{4})")
_PERIOD_MONTH = re.compile(r"THEO THÁNG")
_MONTH = re.compile(r"Tháng (\d{1,2}) năm (\d{4})")


@dataclass
class Target:
    period: str  # "2026-03/K1" or "2026-04"
    urls: list[tuple[str, date]]  # (url, upload day) to try, most likely first


def _names(year: int, month: int, half: int | None) -> list[str]:
    names = []
    for m in dict.fromkeys((str(month), f"{month:02d}")):
        stem = f"{year}-t{m}k{half}-1x(vn-sb)" if half else f"{year}-t{m}-2x(vn-sb)"
        names += [stem, stem.upper()]
    return names


def _upload_days(first: date, last: date, today: date) -> list[date]:
    days = []
    day = first
    while day <= min(last, today):
        days.append(day)
        day += timedelta(days=1)
    return days


def targets(today: date, done_periods: set[str], months_back: int = 1) -> list[Target]:
    """Recent periods not yet stored, each with the file URLs worth trying."""
    result = []
    first_of_month = today.replace(day=1)
    for back in range(months_back + 1):
        start = first_of_month
        for _ in range(back):
            start = (start - timedelta(days=1)).replace(day=1)
        y, m = start.year, start.month
        next_month = (start + timedelta(days=32)).replace(day=1)
        plans = [
            (f"{y}-{m:02d}/K1", 1, _upload_days(start + timedelta(days=15), start + timedelta(days=27), today)),
            (f"{y}-{m:02d}/K2", 2, _upload_days(next_month, next_month + timedelta(days=14), today)),
            (f"{y}-{m:02d}", None, _upload_days(next_month, next_month + timedelta(days=14), today)),
        ]
        for period, half, days in plans:
            if period in done_periods or not days:
                continue
            urls = [(f"{BASE_URL}/{d.year}/{d.month}/{d.day}/{name}.pdf", d) for d in days for name in _names(y, m, half)]
            result.append(Target(period=period, urls=urls))
    return result


def period_of(text: str) -> tuple[str, str] | None:
    """(period, Vietnamese label) printed in the table itself."""
    half = _PERIOD_HALF.search(text)
    if half:
        k, m, y = half.groups()
        return f"{y}-{int(m):02d}/K{k}", f"số liệu sơ bộ kỳ {k} tháng {int(m)}/{y}"
    month = _MONTH.search(text)
    if month and _PERIOD_MONTH.search(text):
        m, y = month.groups()
        return f"{y}-{int(m):02d}", f"số liệu sơ bộ tháng {int(m)}/{y}"
    return None


def read_table(text: str, names: dict[str, str], release: str) -> list[Candidate]:
    """names maps the row name printed by Customs (e.g. "Cà phê") to a commodity code."""
    found = period_of(text)
    if not found or "Sơ bộ" not in text:
        return []
    period, label = found
    is_half = "/K" in period
    candidates = []
    for line in text.splitlines():
        for name, code in names.items():
            esc = re.escape(name)
            if is_half:
                row = re.match(rf"^\s*{NUM}\s+{NUM}\s+({NUM})Tấn\s+\d+\s+{esc}\s+({NUM})\s*$", line)
                if row:
                    value, volume = row.group(1), row.group(2)
            else:
                row = re.match(rf"^\s*\d+\s+{esc}\s+Tấn\s+({NUM})\s+({NUM})\s+{NUM}\s+{NUM}", line)
                if row:
                    volume, value = row.group(1), row.group(2)
            if not row:
                continue
            for metric, number, unit in (("export_volume", volume, "tấn"), ("export_value", value, "USD")):
                candidates.append(
                    Candidate(
                        commodity_code=code,
                        metric=metric,
                        value_text=number,
                        unit=unit,
                        period=period,
                        release=release,
                        excerpt=line.strip(),
                        detail=label,
                        decimal=",",
                    )
                )
    return candidates
