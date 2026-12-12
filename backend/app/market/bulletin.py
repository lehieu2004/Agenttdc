"""Weekly market bulletin (PRD mục 5.2): internal, facts and insights apart, sent for approval."""
import json
import tempfile
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import ApprovalRequest, ApprovalStatus, Department, Task, User
from app.market.catalog import banned_phrases, commodity_config, source_config
from app.market.collector import AGENT_CODE, market_agent
from app.market.models import (
    CITABLE,
    FactStatus,
    MarketBulletin,
    MarketCommodity,
    MarketFact,
    MarketInsight,
    MarketSource,
)
from app.market.query import citation, facts_needing_attention, short_id
from app.market.verification import mark_approved
from app.services import telegram_service
from app.services.approval_engine import create_asset_version_draft, submit_for_review
from app.services.storage_service import upload_media_artifact

VN = ZoneInfo("Asia/Ho_Chi_Minh")
SCOPE = "internal_market_bulletin"
DEPARTMENT_CODE = "FIN_INTEL"
DISCLAIMER = (
    "Tài liệu nội bộ của TDC, chỉ để tham khảo. Hợp đồng phái sinh được nói dưới góc công cụ "
    "quản trị rủi ro giá cho doanh nghiệp; TDC không đưa ra lời khuyên giao dịch."
)
INSIGHT_KINDS = {"highlights": "Ba điều đáng chú ý", "risk": "Góc quản trị rủi ro", "topics": "Gợi ý chủ đề video"}

InsightWriter = Callable[[list[dict]], dict | None]


def is_daily(metric: str) -> bool:
    """Daily price series: the bulletin shows the week's last value and change, not every day."""
    return metric == "settlement_price" or metric.startswith("ico_")


def _daily_metrics_in_db(db: Session) -> list[str]:
    return [m for m in db.scalars(select(MarketFact.metric).distinct()) if is_daily(m)] or ["settlement_price"]


class BannedPhraseError(ValueError):
    """The bulletin contains a phrase that reads like trading advice."""


def find_banned(text: str) -> list[str]:
    lowered = text.lower()
    return [p for p in banned_phrases() if p in lowered]


def _vi(day: str) -> str:
    return datetime.fromisoformat(day[:10]).strftime("%d/%m/%Y")


def _fmt(value: float) -> str:
    return f"{value:+.1f}%".replace(".", ",")


def _week_facts(db: Session, monday: date) -> tuple[list[str], list[str], list[dict], list[str]]:
    """Lines for prices and for new numbers, the facts as data for insights, and their full ids."""
    sunday = monday + timedelta(days=6)
    sources = {s.code: s for s in db.scalars(select(MarketSource))}
    price_lines, other_lines, payload, full_ids = [], [], [], []
    active = db.scalars(
        select(MarketCommodity).where(MarketCommodity.is_active.is_(True)).order_by(MarketCommodity.code)
    ).all()
    for commodity, metric in (
        (c, m) for c in active for m in commodity_config(c).get("metrics", {}) if is_daily(m)
    ):
        prices = db.scalars(
            select(MarketFact)
            .where(
                MarketFact.commodity_code == commodity.code,
                MarketFact.metric == metric,
                MarketFact.status.in_(CITABLE),
                MarketFact.period >= monday.isoformat(),
                MarketFact.period <= sunday.isoformat(),
            )
            .order_by(MarketFact.period)
        ).all()
        if prices:
            last = prices[-1]
            line = f"- {commodity.name_vi}: {last.value_text} {last.unit}"
            ids = [short_id(last.id)]
            if len(prices) > 1 and prices[0].value:
                first = prices[0]
                change = (last.value - first.value) / first.value * 100
                line += f" (so với {first.value_text} ngày {_vi(first.period)}: {_fmt(change)})"
                ids.insert(0, short_id(first.id))
            line += f" — {citation(last, sources[last.source_code])} [{', '.join('F:' + i for i in ids)}]"
            price_lines.append(line)
            payload.extend(
                {"id": short_id(f.id), "commodity": commodity.name_vi, "metric": f.metric, "value": f.value_text,
                 "unit": f.unit, "period": f.period, "source": f.source_code}
                for f in (prices[0], last)
            )
            full_ids.extend({prices[0].id, last.id})

    start = datetime.combine(monday, datetime.min.time(), VN).astimezone(timezone.utc)
    others = db.scalars(
        select(MarketFact)
        .where(
            MarketFact.metric.not_in(_daily_metrics_in_db(db)),
            MarketFact.status.in_(CITABLE),
            MarketFact.published_at >= start,
            MarketFact.published_at < start + timedelta(days=7),
        )
        .order_by(MarketFact.commodity_code, MarketFact.metric)
    ).all()
    names = {c.code: c.name_vi for c in db.scalars(select(MarketCommodity))}
    for f in others:
        other_lines.append(
            f"- {names.get(f.commodity_code, f.commodity_code)}, {f.metric}: {f.value_text} {f.unit} "
            f"(kỳ {f.period}) — {citation(f, sources[f.source_code])} [F:{short_id(f.id)}]"
        )
        payload.append(
            {"id": short_id(f.id), "commodity": names.get(f.commodity_code), "metric": f.metric,
             "value": f.value_text, "unit": f.unit, "period": f.period, "source": f.source_code}
        )
        full_ids.append(f.id)
    return price_lines, other_lines, payload, sorted(set(full_ids))


def _upcoming(db: Session, friday: date) -> list[str]:
    lines = []
    for source in db.scalars(select(MarketSource).order_by(MarketSource.code)):
        for release in source_config(source).get("known_releases", []):
            day = date.fromisoformat(release["date"])
            if friday < day <= friday + timedelta(days=35):
                lines.append(f"- {_vi(release['date'])}: {release['title']}")
    return sorted(lines)


def claude_insights(facts: list[dict]) -> dict | None:
    """Ask the Claude API for insights that quote fact ids. None when the API is not configured."""
    if not settings.anthropic_api_key or not facts:
        return None
    prompt = (
        "Bạn là chuyên viên phân tích của TDC, viết cho lãnh đạo doanh nghiệp mua bán, sản xuất, xuất khẩu "
        "nguyên liệu. Chỉ dựa vào các dữ kiện JSON dưới đây. Trả về JSON với 3 khóa: highlights (tối đa 3), "
        "risk (tối đa 2: doanh nghiệp có thể cân nhắc công cụ phòng ngừa rủi ro giá nào, không nói nên mua "
        "hay bán), topics (3 đến 5 chủ đề video). Mỗi phần tử là {\"text\": ..., \"fact_ids\": [...]} và chỉ "
        "dùng id có trong dữ kiện. Lời văn đời thường, không khẳng định giá sẽ tăng hay giảm.\n\n"
        + json.dumps(facts, ensure_ascii=False)
    )
    resp = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={"model": settings.anthropic_model, "max_tokens": 1500, "messages": [{"role": "user", "content": prompt}]},
        timeout=60.0,
    )
    resp.raise_for_status()
    text = resp.json()["content"][0]["text"]
    return json.loads(text[text.find("{"): text.rfind("}") + 1])


def _clean_insights(raw: dict | None, known_ids: set[str]) -> tuple[list[dict], list[str]]:
    """Keep insights that quote only known facts and contain no banned phrase."""
    kept, dropped = [], []
    for kind in INSIGHT_KINDS:
        for item in (raw or {}).get(kind, []) or []:
            text = str(item.get("text", "")).strip()
            ids = [str(i) for i in item.get("fact_ids", [])]
            if not text or not ids or not set(ids) <= known_ids:
                dropped.append(f"bỏ một nhận định không trỏ về dữ kiện hợp lệ ({kind})")
            elif find_banned(text):
                dropped.append(f"bỏ một nhận định chứa cụm từ trong danh sách cấm ({kind})")
            else:
                kept.append({"kind": kind, "text": text, "fact_ids": ids})
    return kept, dropped


def build_bulletin(db: Session, monday: date, writer: InsightWriter | None = claude_insights) -> dict:
    friday = monday + timedelta(days=4)
    price_lines, other_lines, payload, full_ids = _week_facts(db, monday)
    known_ids = {p["id"] for p in payload}
    try:
        raw_insights = writer(payload) if writer else None
        writer_error = ""
    except Exception as exc:  # a failed AI call still leaves a facts-only bulletin
        raw_insights, writer_error = None, type(exc).__name__
    insights, dropped = _clean_insights(raw_insights, known_ids)
    attention = facts_needing_attention(db)
    conflicts = [a for a in attention if a["status"] == FactStatus.CONFLICT.value]
    waiting = [a for a in attention if a["status"] == FactStatus.RAW.value]

    out = [f"# Bản tin thị trường tuần {_vi(monday.isoformat())} – {_vi(friday.isoformat())}", "", f"_{DISCLAIMER}_", ""]
    out += ["## PHẦN A — DỮ KIỆN (có nguồn, đã xác minh)", "", "### Giá trong tuần (giá thanh toán MXV, giá chỉ báo ICO)"]
    out += price_lines or ["- Chưa có giá đã xác minh trong tuần."]
    out += ["", "### Số liệu mới công bố trong tuần"]
    out += other_lines or ["- Không có."]
    out += ["", "### Lịch công bố sắp tới"]
    out += _upcoming(db, friday) or ["- Chưa có lịch đã biết."]
    out += ["", "### Chưa dùng được"]
    out += [f"- XUNG ĐỘT: {c['commodity_name']}, {c['metric']}, kỳ {c['period']}, {c['source']} = {c['value_text']} ({c['reason']})" for c in conflicts]
    out += [f"- {len(waiting)} số liệu đang ở trạng thái RAW (chưa xác minh)."] if waiting else []
    if not conflicts and not waiting:
        out.append("- Không có.")

    out += ["", "## PHẦN B — NHẬN ĐỊNH (AI soạn, chưa phải quan điểm chính thức cho tới khi Director duyệt)"]
    if insights:
        for kind, title in INSIGHT_KINDS.items():
            items = [i for i in insights if i["kind"] == kind]
            if items:
                out += ["", f"### {title}"]
                out += [f"- {i['text']} [{', '.join('F:' + x for x in i['fact_ids'])}]" for i in items]
    else:
        reason = f"lỗi khi gọi Claude API ({writer_error})" if writer_error else "chưa cấu hình Claude API hoặc chưa có dữ kiện"
        out += ["", f"- Chưa có nhận định: {reason}."]
    if dropped:
        out += ["", "_Ghi chú kiểm tra: " + "; ".join(dropped) + "._"]
    content = "\n".join(out) + "\n"

    found = find_banned(content)
    if found:
        raise BannedPhraseError(f"Bản tin chứa cụm từ cấm: {found}")
    return {"content": content, "fact_ids": full_ids, "insights": insights, "dropped": dropped}


def _department(db: Session) -> Department:
    dept = db.scalar(select(Department).where(Department.code == DEPARTMENT_CODE))
    if dept is None:
        dept = Department(code=DEPARTMENT_CODE, name="Financial Intelligence")
        db.add(dept)
        db.flush()
    return dept


def publish_bulletin(
    db: Session, monday: date, writer: InsightWriter | None = claude_insights, notify: bool = True
) -> tuple[MarketBulletin, bool]:
    """Build the week's bulletin once, send it to the Approval Engine (IN_REVIEW) and tell the Director."""
    existing = db.scalar(select(MarketBulletin).where(MarketBulletin.week_start == monday.isoformat()))
    if existing is not None:
        return existing, False
    agent = market_agent(db)
    built = build_bulletin(db, monday, writer)

    task = Task(
        title=f"Bản tin thị trường tuần {_vi(monday.isoformat())}",
        description="Bản tin nội bộ của Agent Dữ liệu thị trường (ADR-0010).",
        department_id=_department(db).id,
        target_scope=SCOPE,
        created_by_id=agent.id,
        assigned_agent_code=AGENT_CODE,
    )
    db.add(task)
    db.flush()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "bulletin.md"
        path.write_text(built["content"], encoding="utf-8")
        uri = upload_media_artifact(path, f"media/{task.id}/market-bulletin-{monday.isoformat()}.md", "text/markdown")
    _, request = create_asset_version_draft(
        db, task=task, approval_scope=SCOPE, artifact_uri=uri, summary=task.title, actor=agent
    )
    request = submit_for_review(db, request_id=request.id, actor=agent, note="Bản tin thị trường tuần")

    bulletin = MarketBulletin(
        week_start=monday.isoformat(),
        content=built["content"],
        fact_ids=json.dumps(built["fact_ids"]),
        approval_request_id=request.id,
    )
    db.add(bulletin)
    db.flush()
    for position, insight in enumerate(built["insights"]):
        db.add(
            MarketInsight(
                bulletin_id=bulletin.id,
                kind=insight["kind"],
                text=insight["text"],
                fact_ids=json.dumps(insight["fact_ids"]),
                position=position,
            )
        )
    db.commit()

    if notify and telegram_service.is_configured():
        highlights = [i["text"] for i in built["insights"] if i["kind"] == "highlights"]
        lines = [f"📊 {task.title} đã sẵn sàng (tài liệu nội bộ)."]
        lines += [f"• {h}" for h in highlights[:3]]
        lines.append(f"Xem và duyệt trên Dashboard: {settings.dashboard_url}")
        telegram_service.send_message("\n".join(lines))
    return bulletin, True


def sync_approvals(db: Session) -> int:
    """After the Director decides on a bulletin, move its insights (and quoted facts) to APPROVED."""
    changed = 0
    pending = db.scalars(select(MarketBulletin).where(MarketBulletin.approval_synced.is_(False))).all()
    for bulletin in pending:
        request = db.get(ApprovalRequest, bulletin.approval_request_id) if bulletin.approval_request_id else None
        if request is None or request.approval_status in (ApprovalStatus.DRAFT.value, ApprovalStatus.IN_REVIEW.value):
            continue
        approved = request.approval_status in (ApprovalStatus.APPROVED.value, ApprovalStatus.RELEASED.value)
        director = db.get(User, request.approved_by_id) if approved and request.approved_by_id else None
        for insight in db.scalars(select(MarketInsight).where(MarketInsight.bulletin_id == bulletin.id)):
            insight.status = "APPROVED" if director else request.approval_status
        if director is not None:
            quoted = json.loads(bulletin.fact_ids)
            for fact in db.scalars(select(MarketFact).where(MarketFact.id.in_(quoted))):
                mark_approved(db, fact=fact, director=director, reason=f"Bản tin tuần {bulletin.week_start} được duyệt")
        bulletin.approval_synced = True
        changed += 1
    db.commit()
    return changed


def week_monday(today: date) -> date:
    return today - timedelta(days=today.weekday())


def now_vn() -> datetime:
    return datetime.now(timezone.utc).astimezone(VN)
