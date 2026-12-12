"""Agent Dữ liệu thị trường (ADR-0010): acceptance criteria 1–9 of the PRD, mục 8.1."""
import json
import re
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.models import ApprovalRequest, AuditLog, User, UserRole
from app.db.session import Base
from app.market import bulletin, collector, fetcher
from app.market.catalog import CONFIG_DIR, set_source_terms, sync_catalog
from app.market.fetcher import Fetcher, FetchRefused
from app.market.models import (
    AppendOnlyError,
    FactStatus,
    MarketFact,
    MarketFactEvent,
    MarketInsight,
    MarketRawItem,
    MarketSource,
)
from app.market.query import citable_facts, facts_needing_attention
from app.market.verification import Candidate, add_candidate, parse_number
from app.services.approval_engine import decide_approval
from app.services.auth_service import set_password

MXV_URL = "https://mxv.com.vn/vi/du-lieu-giao-dich"


def tape_item(code: str, name: str, price: str, session: str | None) -> str:
    title = f' title="Giá thanh toán phiên {session}"' if session else ""
    return (
        f'<a class="s2-tape__item s2-tape__item--market"{title} href="/vi/san-pham/chi-tiet/{code}">'
        f'<span class="s2-tape__name">{name}</span><strong class="num s2-tape__price">{price}</strong>'
        f'<em class="num s2-tape__chg"><svg><polygon points="5,9"></polygon></svg>-2.00%</em></a>'
    )


def mxv_page(session: str = "08/12/2026", robusta: str = "2.927,00") -> str:
    items = [
        tape_item("KCE", "CAFE ARABICA 03/2027", "267,25", session),
        tape_item("LRC", "CAFE ROBUSTA 01/2027", robusta, session),
        tape_item("ZFT", "CAO SU TSR20 01/2027", "172,30", session),
        tape_item("CCE", "CA CAO 03/2027", "5.097,00", session),
        tape_item("CTE", "BÔNG 03/2027", "86,43", None),  # no settlement title: skipped
    ]
    tape = "".join(items)
    return f"<html><body><div>{tape}{tape}</div><script>var x = 1;</script></body></html>"


class Web:
    """A fake internet: pages by URL, robots.txt by host."""

    def __init__(self) -> None:
        self.pages: dict[str, tuple[str, str]] = {MXV_URL: (mxv_page(), "text/html; charset=utf-8")}
        self.robots = {"mxv.com.vn": "User-Agent: *\nDisallow: /api/\n"}
        self.requests: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requests.append(url)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=self.robots.get(request.url.host, ""))
        if url not in self.pages:
            return httpx.Response(404)
        body, kind = self.pages[url]
        return httpx.Response(200, content=body.encode("utf-8"), headers={"content-type": kind})

    def fetcher(self) -> Fetcher:
        return Fetcher(httpx.Client(transport=httpx.MockTransport(self.handler)))


def fake_upload(local_path: Path, object_key: str, content_type: str) -> str:
    target = Path(settings.local_media_dir) / object_key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(Path(local_path).read_bytes())
    return f"local://{object_key}"


@pytest.fixture()
def env(tmp_path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "local_media_dir", str(tmp_path / "media"))
    monkeypatch.setattr(settings, "telegram_bot_token", "")  # never message a real person
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(fetcher, "upload_media_artifact", fake_upload)
    monkeypatch.setattr(bulletin, "upload_media_artifact", fake_upload)

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine, autoflush=False)()
    users = {}
    for key, role in (
        ("director", UserRole.HUMAN_DIRECTOR),
        ("sysadmin", UserRole.SYSTEM_ADMIN),
        ("media_agent", UserRole.AGENT_SERVICE),
        ("market_data_agent", UserRole.MARKET_DATA_AGENT),
    ):
        user = User(username=key, display_name=key, role=role.value)
        db.add(user)
        db.flush()
        users[key] = user
    db.commit()
    set_password(db, users["director"], "a-long-test-password")
    sync_catalog(db)
    yield db, users, Web()
    db.close()


def allow(db, users, code: str, status: str = "DUOC_DUNG_NOI_BO") -> None:
    set_source_terms(db, actor=users["director"], code=code, terms_status=status, note="test")


def fact(db, commodity: str, source: str = "MXV") -> MarketFact:
    return db.scalar(
        select(MarketFact).where(MarketFact.commodity_code == commodity, MarketFact.source_code == source)
    )


# ---- Sources and terms ------------------------------------------------------------------------

def test_nothing_is_collected_until_the_director_allows_the_source(env) -> None:
    db, users, web = env
    summary = collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    assert summary["sources"]["MXV"].startswith("bỏ qua")
    assert db.scalar(select(MarketFact.id)) is None
    assert web.requests == []


def test_only_the_director_changes_terms(env) -> None:
    db, users, _ = env
    for who in ("sysadmin", "media_agent", "market_data_agent"):
        with pytest.raises(PermissionError):
            set_source_terms(db, actor=users[who], code="MXV", terms_status="DUOC_DANG_CONG_KHAI", note="x")
    denied = db.scalars(select(AuditLog).where(AuditLog.action == "MARKET_TERMS_CHANGE_DENIED")).all()
    assert len(denied) == 3
    assert db.scalar(select(MarketSource).where(MarketSource.code == "MXV")).terms_status == "CHUA_KIEM_TRA"


def test_resyncing_config_keeps_the_directors_terms(env) -> None:
    db, users, _ = env
    allow(db, users, "MXV")
    sync_catalog(db)
    assert db.scalar(select(MarketSource).where(MarketSource.code == "MXV")).terms_status == "DUOC_DUNG_NOI_BO"


def test_forbidden_sources_are_forbidden_from_the_start(env) -> None:
    db, _, _ = env
    for code in ("ICE", "REUTERS", "BLOOMBERG"):
        assert db.scalar(select(MarketSource).where(MarketSource.code == code)).terms_status == "CAM"


def test_fetch_refuses_other_domains_and_robots(env) -> None:
    db, users, web = env
    allow(db, users, "MXV")
    source = db.scalar(select(MarketSource).where(MarketSource.code == "MXV"))
    f = web.fetcher()
    for url in ("https://evil.example/x", "http://mxv.com.vn/vi/du-lieu-giao-dich", "https://mxv.com.vn.evil.io/"):
        with pytest.raises(FetchRefused):
            f.fetch(source, url)
    with pytest.raises(FetchRefused, match="robots"):
        f.fetch(source, "https://mxv.com.vn/api/prices")
    assert not any("evil" in u or "/api/" in u for u in web.requests)


# ---- Collecting MXV settlement prices ---------------------------------------------------------

def test_collect_reads_settlement_prices_of_active_commodities(env) -> None:
    db, users, web = env
    allow(db, users, "MXV")
    summary = collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    assert summary["sources"]["MXV"]["facts_new"] == 2  # Arabica, Robusta; rubber and cocoa are off
    robusta = fact(db, "ROBUSTA")
    assert robusta.value == 2927.0 and robusta.unit == "USD/tấn" and robusta.period == "2026-12-08"
    assert robusta.status == FactStatus.VERIFIED.value
    assert robusta.detail.startswith("Hợp đồng 01/2027")
    assert robusta.source_url == MXV_URL and robusta.published_at and robusta.collected_at
    assert fact(db, "COTTON") is None  # no settlement title on the page
    assert fact(db, "RUBBER_TSR20") is None  # not active for now
    row = citable_facts(db, commodity="robusta")[0]
    assert row["citation"] == "theo MXV, Hợp đồng 01/2027, giá thanh toán phiên, 08/12/2026"
    assert row["internal_only"] is True and "không đưa" in row["warning"]


def test_collecting_twice_adds_nothing(env) -> None:
    db, users, web = env
    allow(db, users, "MXV")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    before = (db.query(MarketFact).count(), db.query(MarketRawItem).count())
    summary = collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    assert summary["sources"]["MXV"] == {"documents": 1, "new_documents": 0, "facts_new": 0}
    assert (db.query(MarketFact).count(), db.query(MarketRawItem).count()) == before


def test_a_new_commodity_needs_only_a_config_row(env, tmp_path) -> None:
    db, users, web = env
    config = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, config)
    data = json.loads((config / "commodities.json").read_text(encoding="utf-8"))
    next(c for c in data["commodities"] if c["code"] == "COCOA")["is_active"] = True
    (config / "commodities.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    sync_catalog(db, config)
    allow(db, users, "MXV")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    assert fact(db, "COCOA").value == 5097.0


def test_a_big_jump_waits_for_a_person(env) -> None:
    db, users, web = env
    allow(db, users, "MXV")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    web.pages[MXV_URL] = (mxv_page("09/12/2026", robusta="3.800,00"), "text/html")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 10))
    jumped = db.scalar(select(MarketFact).where(MarketFact.period == "2026-12-09", MarketFact.commodity_code == "ROBUSTA"))
    assert jumped.status == FactStatus.RAW.value and "ngưỡng" in jumped.status_reason
    assert any(r["id"] == jumped.id[:8] for r in facts_needing_attention(db))


def test_stale_prices_are_reported(env) -> None:
    db, users, web = env
    allow(db, users, "MXV")
    summary = collector.collect(db, web.fetcher(), today=date(2026, 12, 20))
    assert any("đã cũ" in w for w in summary["warnings"])


# ---- Verification rules -----------------------------------------------------------------------

def ico_doc(web: Web, path: str, text: str) -> str:
    url = f"https://ico.org/documents/{path}"
    web.pages[url] = (text, "text/plain")
    return url


def candidate(**kw) -> dict:
    base = {
        "commodity_code": "COFFEE", "metric": "ico_composite_price", "value_text": "326.38",
        "unit": "US cent/lb", "period": "2026-12-08", "release": "2026-12-09",
        "excerpt": "I-CIP 326.38", "decimal": ".",
    }
    return base | kw


def test_a_number_must_be_written_in_the_document(env) -> None:
    db, users, web = env
    allow(db, users, "ICO")
    url = ico_doc(web, "a.txt", "Daily prices. I-CIP 326.38 US cents/lb.")
    collector.import_document(db, source_code="ICO", url=url, fetcher=web.fetcher(), candidates=[
        candidate(),
        candidate(period="2026-12-07", value_text="330.00", excerpt="I-CIP 330.00"),  # invented
        candidate(period="2026-12-06", value_text="999", excerpt="I-CIP 326.38"),  # number not in excerpt
    ])
    statuses = {f.period: (f.status, f.status_reason) for f in db.scalars(select(MarketFact))}
    assert statuses["2026-12-08"][0] == "VERIFIED"
    assert statuses["2026-12-07"] == ("RAW", "Trích đoạn không có nguyên văn trong tài liệu gốc")
    assert statuses["2026-12-06"] == ("RAW", "Trích đoạn không chứa con số")


def test_wrong_unit_or_metric_is_rejected(env) -> None:
    db, users, web = env
    allow(db, users, "ICO")
    url = ico_doc(web, "b.txt", "I-CIP 326.38")
    collector.import_document(db, source_code="ICO", url=url, fetcher=web.fetcher(), candidates=[
        candidate(unit="USD/tấn"), candidate(metric="spot_price", period="2026-12-01"),
    ])
    assert {f.status for f in db.scalars(select(MarketFact))} == {"REJECTED"}


def test_a_later_release_supersedes_the_earlier_one(env) -> None:
    db, users, web = env
    allow(db, users, "VN_CUSTOMS")
    first = "https://files.customs.gov.vn/2026-11-k1-a.txt"
    second = "https://files.customs.gov.vn/2026-11-k1-b.txt"
    web.pages[first] = ("Cà phê 148.000 tấn", "text/plain")
    web.pages[second] = ("Cà phê (điều chỉnh) 150.000 tấn", "text/plain")
    row = {"commodity_code": "COFFEE", "metric": "export_volume", "unit": "tấn", "period": "2026-11/K1",
           "decimal": ","}
    collector.import_document(db, source_code="VN_CUSTOMS", url=first, fetcher=web.fetcher(), candidates=[
        row | {"value_text": "148.000", "excerpt": "Cà phê 148.000 tấn", "release": "a",
               "published_at": "2026-11-20T09:00:00+07:00"}])
    collector.import_document(db, source_code="VN_CUSTOMS", url=second, fetcher=web.fetcher(), candidates=[
        row | {"value_text": "150.000", "excerpt": "150.000 tấn", "release": "b",
               "published_at": "2026-12-05T09:00:00+07:00"}])
    by_release = {f.release: f for f in db.scalars(select(MarketFact))}
    assert by_release["a"].value == 148000 and by_release["a"].status == "SUPERSEDED"
    assert by_release["b"].status == "VERIFIED"
    events = db.scalars(select(MarketFactEvent).where(MarketFactEvent.fact_id == by_release["a"].id)).all()
    assert [e.to_status for e in events] == ["RAW", "VERIFIED", "SUPERSEDED"]


def test_two_sources_that_disagree_are_both_held(env) -> None:
    db, users, web = env
    allow(db, users, "VN_CUSTOMS")
    allow(db, users, "VN_NSO")
    web.pages["https://files.customs.gov.vn/t.txt"] = ("Cà phê 148.000 tấn", "text/plain")
    web.pages["https://www.nso.gov.vn/t.txt"] = ("Cà phê ước 160.000 tấn", "text/plain")
    row = {"commodity_code": "COFFEE", "metric": "export_volume", "unit": "tấn", "period": "2026-11",
           "release": "r", "decimal": ","}
    collector.import_document(db, source_code="VN_CUSTOMS", url="https://files.customs.gov.vn/t.txt",
                              fetcher=web.fetcher(),
                              candidates=[row | {"value_text": "148.000", "excerpt": "Cà phê 148.000 tấn"}])
    collector.import_document(db, source_code="VN_NSO", url="https://www.nso.gov.vn/t.txt", fetcher=web.fetcher(),
                              candidates=[row | {"value_text": "160.000", "excerpt": "ước 160.000 tấn"}])
    assert {f.status for f in db.scalars(select(MarketFact))} == {"CONFLICT"}
    assert citable_facts(db, commodity="COFFEE") == []


def test_a_secondary_source_needs_a_primary_to_agree(env) -> None:
    db, users, web = env
    reuters = db.scalar(select(MarketSource).where(MarketSource.code == "REUTERS"))
    reuters.domains = "news.example"
    db.commit()
    allow(db, users, "REUTERS")
    allow(db, users, "VN_CUSTOMS")
    web.pages["https://news.example/a"] = ("Xuất khẩu cà phê đạt 148.000 tấn", "text/plain")
    web.pages["https://files.customs.gov.vn/k.txt"] = ("Cà phê 148.000 tấn", "text/plain")
    row = {"commodity_code": "COFFEE", "metric": "export_volume", "unit": "tấn", "period": "2026-10",
           "release": "r", "value_text": "148.000", "decimal": ","}
    collector.import_document(db, source_code="REUTERS", url="https://news.example/a", fetcher=web.fetcher(),
                              candidates=[row | {"excerpt": "đạt 148.000 tấn"}])
    assert fact(db, "COFFEE", "REUTERS").status == "RAW"
    collector.import_document(db, source_code="VN_CUSTOMS", url="https://files.customs.gov.vn/k.txt",
                              fetcher=web.fetcher(), candidates=[row | {"excerpt": "Cà phê 148.000 tấn"}])
    assert fact(db, "COFFEE", "REUTERS").status == "VERIFIED"


# ---- Permissions and immutability -------------------------------------------------------------

def test_only_the_market_agent_adds_facts(env) -> None:
    db, users, web = env
    allow(db, users, "MXV")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    raw = db.scalar(select(MarketRawItem))
    source = db.scalar(select(MarketSource).where(MarketSource.code == "MXV"))
    for who in ("director", "sysadmin", "media_agent"):
        with pytest.raises(PermissionError):
            add_candidate(db, actor=users[who], source=source, raw=raw, candidate=Candidate(**candidate()))


def test_stored_rows_cannot_be_rewritten(env) -> None:
    db, users, web = env
    allow(db, users, "MXV")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    robusta = fact(db, "ROBUSTA")
    robusta.value = 1.0
    with pytest.raises(AppendOnlyError):
        db.flush()
    db.rollback()
    for obj in (fact(db, "ROBUSTA"), db.scalar(select(MarketRawItem)), db.scalar(select(MarketFactEvent))):
        db.delete(obj)
        with pytest.raises(AppendOnlyError):
            db.flush()
        db.rollback()
    raw = db.scalar(select(MarketRawItem))
    raw.text_content = "changed"
    with pytest.raises(AppendOnlyError):
        db.flush()
    db.rollback()


def test_a_fact_without_its_source_is_refused_by_the_database(env) -> None:
    db, users, _ = env
    db.add(MarketFact(commodity_code="ROBUSTA", metric="settlement_price", value=1.0, value_text="1",
                      unit="USD/tấn", period="2026-12-01", release="x", source_code="MXV", excerpt="1",
                      published_at=datetime.now(timezone.utc), collected_at=datetime.now(timezone.utc),
                      created_by=users["market_data_agent"].id))  # no source_url, no raw item
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_market_code_holds_no_secrets() -> None:
    root = Path(__file__).resolve().parents[1] / "app" / "market"
    pattern = re.compile(r"(sk-ant-|api_key\s*=\s*['\"][^'\"]+['\"]|password\s*=\s*['\"][^'\"]+['\"])", re.I)
    for path in root.rglob("*"):
        if path.suffix in (".py", ".json"):
            assert not pattern.search(path.read_text(encoding="utf-8")), path


# ---- Weekly bulletin --------------------------------------------------------------------------

def week_of_prices(env) -> None:
    db, users, web = env
    allow(db, users, "MXV")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 9))
    web.pages[MXV_URL] = (mxv_page("11/12/2026", robusta="2.990,00"), "text/html")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 11))


def test_bulletin_separates_facts_and_insights_and_drops_bad_insights(env) -> None:
    db, _, _ = env
    week_of_prices(env)
    robusta_ids = sorted(f.id[:8] for f in db.scalars(select(MarketFact).where(MarketFact.commodity_code == "ROBUSTA")))

    def writer(facts):
        return {
            "highlights": [
                {"text": "Giá Robusta tăng trong tuần, chi phí đầu vào của nhà rang xay tăng theo.", "fact_ids": robusta_ids},
                {"text": "Một con số tự nghĩ ra.", "fact_ids": ["deadbeef"]},
            ],
            "risk": [{"text": "Doanh nghiệp nên mua ngay hợp đồng.", "fact_ids": robusta_ids}],
            "topics": [{"text": "Chốt giá đầu vào cà phê: doanh nghiệp làm thế nào?", "fact_ids": robusta_ids[:1]}],
        }

    built = bulletin.build_bulletin(db, date(2026, 12, 7), writer)
    text = built["content"]
    assert text.index("PHẦN A — DỮ KIỆN") < text.index("PHẦN B — NHẬN ĐỊNH")
    assert "Cà phê Robusta: 2.990,00 USD/tấn" in text and "+2,2%" in text
    assert all(f"F:{i}" in text for i in robusta_ids)
    assert "nên mua" not in text and "tự nghĩ ra" not in text
    assert [i["kind"] for i in built["insights"]] == ["highlights", "topics"]
    assert "07/01/2027: CONAB" in text  # upcoming release calendar
    assert bulletin.find_banned(text) == []


def test_bulletin_without_claude_is_facts_only(env) -> None:
    db, _, _ = env
    week_of_prices(env)
    built = bulletin.build_bulletin(db, date(2026, 12, 7), writer=None)
    assert "Chưa có nhận định" in built["content"] and built["insights"] == []


def test_bulletin_goes_to_the_director_and_the_agent_cannot_approve_it(env) -> None:
    db, users, _ = env
    week_of_prices(env)
    ids = [f.id[:8] for f in db.scalars(select(MarketFact).where(MarketFact.commodity_code == "ARABICA"))]
    writer = lambda facts: {"highlights": [{"text": "Arabica giữ giá.", "fact_ids": ids}]}  # noqa: E731
    item, created = bulletin.publish_bulletin(db, date(2026, 12, 7), writer)
    assert created
    assert bulletin.publish_bulletin(db, date(2026, 12, 7), writer) == (item, False)
    request = db.get(ApprovalRequest, item.approval_request_id)
    assert request.approval_status == "IN_REVIEW" and request.approval_scope == "internal_market_bulletin"

    for who in ("market_data_agent", "sysadmin"):
        with pytest.raises(HTTPException) as exc:
            decide_approval(db, request_id=request.id, decision="APPROVED", actor=users[who])
        assert exc.value.status_code == 403
    assert bulletin.sync_approvals(db) == 0

    decide_approval(db, request_id=request.id, decision="APPROVED", actor=users["director"])
    assert bulletin.sync_approvals(db) == 1
    assert {i.status for i in db.scalars(select(MarketInsight))} == {"APPROVED"}
    quoted = set(json.loads(item.fact_ids))
    assert quoted and all(db.get(MarketFact, i).status == "APPROVED" for i in quoted)


def test_bulletin_with_a_banned_phrase_is_not_sent(env, monkeypatch: pytest.MonkeyPatch) -> None:
    db, _, _ = env
    week_of_prices(env)
    monkeypatch.setattr(bulletin, "DISCLAIMER", "Chắc chắn tăng.")
    with pytest.raises(bulletin.BannedPhraseError):
        bulletin.publish_bulletin(db, date(2026, 12, 7), writer=None)
    assert db.scalar(select(ApprovalRequest.id)) is None


@pytest.mark.parametrize(
    ("text", "decimal", "value"),
    [("2.927,00", None, 2927.0), ("2,927.00", None, 2927.0), ("326.38", None, 326.38),
     ("148.000", ",", 148000.0), ("267,25", ",", 267.25), ("1,234,567", ".", 1234567.0)],
)
def test_numbers_are_read_in_the_sources_format(text, decimal, value) -> None:
    assert parse_number(text, decimal) == value


def test_config_keeps_every_group_but_only_coffee_is_on() -> None:
    rows = json.loads((CONFIG_DIR / "commodities.json").read_text(encoding="utf-8"))["commodities"]
    codes = [r["code"] for r in rows]
    mxv = [r["mxv_symbol"] for r in rows if r["mxv_symbol"]]
    assert len(codes) == len(set(codes)) and len(mxv) == len(set(mxv))
    assert {r["group"] for r in rows} == {"AGRICULTURE", "INDUSTRIAL_MATERIALS", "METALS", "ENERGY"}
    assert {r["code"] for r in rows if r["is_active"]} == {"COFFEE", "ARABICA", "ROBUSTA"}
    for r in rows:
        assert r["metrics"] and all(m.get("unit") for m in r["metrics"].values()), r["code"]


# ---- ICO and Customs readers ------------------------------------------------------------------

ICIP_TEXT = """ICO Indicator Prices - December 2026 (I-CIP)
In US cents/lb
I-CIP Colombian  Milds Other Milds Brazilian  Naturals Robustas
1-Dec 237.85 331.15 311.38 269.76 143.01
2-Dec 240.06 334.10 314.34 272.53 144.10
11-Dec
Average 238.95 332.62 312.86 271.14 143.55
"""

CUSTOMS_HALF = """CỤC HẢI QUAN
XUẤT KHẨU HÀNG HÓA THEO KỲ
Kỳ 1 tháng 11 năm 2026
Sơ bộ
 2.188.092.594 462.476 430.584.329Tấn 4 Cà phê  94.560
 610.440.931 337.149 106.851.157Tấn 24 Cao su  55.973
"""

CUSTOMS_MONTH = """CỤC HẢI QUAN
Tháng 11 năm 2026
XUẤT KHẨU HÀNG HÓA THEO THÁNG
Sơ bộ
 4 Cà phê Tấn  189.894  822.538.422  782.017  3.578.105.898-15,2 -17,5 11,7 -9,8
"""


def test_ico_daily_prices_are_read_and_verified(env) -> None:
    db, users, web = env
    allow(db, users, "ICO")
    web.pages["https://ico.org/documents/I-CIP.pdf"] = (ICIP_TEXT, "text/plain")
    summary = collector.collect(db, web.fetcher(), today=date(2026, 12, 3))
    assert summary["sources"]["ICO"]["facts_new"] == 10  # 2 days x 5 columns; empty day and average skipped
    composite = citable_facts(db, commodity="COFFEE", metric="ico_composite_price")
    assert [(r["period"], r["value"]) for r in composite] == [("2026-12-02", 240.06), ("2026-12-01", 237.85)]
    robustas = citable_facts(db, metric="ico_group_robustas")[0]
    assert robustas["value"] == 144.10 and robustas["citation"].startswith("theo Tổ chức Cà phê Quốc tế (ICO)")


def test_customs_files_are_found_by_name_and_read(env) -> None:
    db, users, web = env
    allow(db, users, "VN_CUSTOMS")
    base = "https://files.customs.gov.vn/CustomsCMS/TONG_CUC"
    web.pages[f"{base}/2026/11/18/2026-T11K1-1X(VN-SB).pdf"] = (CUSTOMS_HALF, "text/plain")
    web.pages[f"{base}/2026/12/4/2026-t11-2x(vn-sb).pdf"] = (CUSTOMS_MONTH, "text/plain")
    summary = collector.collect(db, web.fetcher(), today=date(2026, 12, 12))
    assert summary["sources"]["VN_CUSTOMS"]["documents"] == 2
    rows = {(r["period"], r["metric"]): r for r in citable_facts(db, commodity="COFFEE")}
    assert rows[("2026-11/K1", "export_volume")]["value"] == 94560
    assert rows[("2026-11/K1", "export_value")]["value"] == 430584329
    assert rows[("2026-11", "export_volume")]["value"] == 189894
    assert rows[("2026-11", "export_value")]["citation"] == "theo Cục Hải quan, số liệu sơ bộ tháng 11/2026"
    assert citable_facts(db, commodity="RUBBER") == []  # rubber is not active
    k1 = db.scalar(select(MarketRawItem).where(MarketRawItem.url.contains("T11K1")))
    assert k1.published_at is not None  # the upload day in the folder name

    asked = len(web.requests)
    collector.collect(db, web.fetcher(), today=date(2026, 12, 12))
    found_again = [u for u in web.requests[asked:] if "T11K1" in u or "t11-2x" in u]
    assert found_again == []  # periods already stored are not searched again


def test_unexpected_layouts_give_no_numbers() -> None:
    from app.market.readers.customs import read_table
    from app.market.readers.ico import read_icip

    assert read_icip("Some other PDF\n1-Dec 1.00 2.00 3.00 4.00 5.00", "COFFEE", {"ico_composite_price"}) == []
    assert read_table(CUSTOMS_HALF.replace("Sơ bộ", "Chính thức"), {"Cà phê": "COFFEE"}, "r") == []


def test_reading_the_store_writes_nothing(env, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """Agent B's schedules must not change the database; market-facts only reads."""
    from types import SimpleNamespace

    from app import cli
    from app.market import catalog

    db, users, web = env
    allow(db, users, "MXV")
    collector.collect(db, web.fetcher(), today=date(2026, 12, 9))

    def refuse(*_a, **_kw):
        raise AssertionError("a read-only command tried to write")

    monkeypatch.setattr(catalog, "sync_catalog", refuse)
    monkeypatch.setattr(bulletin, "sync_approvals", refuse)
    args = SimpleNamespace(command="market-facts", commodity="ROBUSTA", metric=None, since="2026-10-01")
    cli._market_command(db, args)
    rows = json.loads(capsys.readouterr().out)
    assert rows[0]["citation"].startswith("theo MXV") and not db.dirty and not db.new
