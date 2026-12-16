"""Server-side account commands. Run from backend/:

    python -m app.cli set-password admin
    python -m app.cli issue-agent-token media_agent --days 30
    python -m app.cli script-feedback    list the scripts the Director wants rewritten
    python -m app.cli content-inputs     list the ideas the Director sent for next week

Content editor agent, Agent B (ADR-0011):
    python -m app.cli script-history --since 2026-12-01
                                                     the Director's edits as before/after pairs, JSON
    python -m app.cli script-sheet-edit --file sheet.json
                                                     save the Director's edits made on the Google Sheet
    python -m app.cli script-check --date 2026-12-14 problems with a script before sending (reads only)
    python -m app.cli content-run --job tdc-kich-ban-tuan --status THANH_CONG --summary "..."
                                                     show one run of a schedule on the Dashboard

Video editor agent, Agent C (ADR-0012):
    python -m app.cli video-edit 1 --date 2026-12-14 edit VIDEO/Video gốc/1 with that day's approved
                                                     script and send it to the Dashboard for approval
    python -m app.cli video-runs [--folder 1]        every edit with its measurements, JSON

Quality control agent, Agent D (ADR-0013):
    python -m app.cli qc-video <version_id>          check again a draft video (Agent C calls this itself)
    python -m app.cli qc-reports [--version ...]     check reports, newest first, JSON

Learning agent, Agent E (ADR-0014):
    python -m app.cli learning-run [--date 2026-12-20] [--no-send]
                                                     the weekly run (Sunday 21:00): edit ideas, rule
                                                     proposals, video numbers, sample videos, report
    python -m app.cli learning-report                the latest weekly report, JSON
    python -m app.cli style-rules [--kind DIEN_DAT]  confirmed rules, JSON (reads only)
    python -m app.cli metrics-import --file x.csv    read one TikTok analytics file (CSV)
    python -m app.cli youtube-connect                Director only, once: allow reading the YouTube
                                                     channel's numbers (opens the Google sign-in page)

Market data agent (ADR-0010):
    python -m app.cli market-collect                 collect from allowed sources and verify
    python -m app.cli market-facts --commodity ROBUSTA --since 2026-12-01
                                                     facts Agent B may quote, as JSON
    python -m app.cli market-attention               RAW and CONFLICT facts, with the reason
    python -m app.cli market-import ICO URL facts.json
                                                     check numbers proposed from one document
    python -m app.cli market-bulletin [--week 2026-12-14]
                                                     build the weekly bulletin, send it for approval
    python -m app.cli market-sources                 list sources and their terms status
    python -m app.cli market-source-terms MXV DUOC_DUNG_NOI_BO --note "..." --by admin
                                                     Director only: asks for the Director's password
"""
import argparse
import getpass
import json
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.db.models import User, UserRole
from app.market.models import TermsStatus
from app.db.session import Base, SessionLocal, engine
from app.services.auth_service import create_session, set_password
from app.services import agent_control, script_history
from app.services.script_service import inputs_for_week, is_day, scripts_to_rewrite


# Commands that start work by themselves (a schedule or a hand run). A paused agent must not run them.
PAUSABLE_COMMANDS = {
    "market-collect": "market_data_agent",
    "market-bulletin": "market_data_agent",
    "learning-run": "learning_agent",
}


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    pw = commands.add_parser("set-password", help="Set the password of a human account")
    pw.add_argument("username")
    tk = commands.add_parser("issue-agent-token", help="Print a new token for an agent account")
    tk.add_argument("username")
    tk.add_argument("--days", type=int, default=30)
    commands.add_parser("script-feedback", help="List scripts to rewrite, as JSON")
    inputs = commands.add_parser("content-inputs", help="List the Director's ideas for a week, as JSON")
    inputs.add_argument("--week", help="Its Monday, e.g. 2026-12-14. Default: the coming Monday")
    hist = commands.add_parser("script-history", help="The Director's script edits as before/after pairs")
    hist.add_argument("--since", required=True, help="First script date, e.g. 2026-12-01")
    sheet = commands.add_parser("script-sheet-edit", help="Save the Director's edits made on the Sheet")
    sheet.add_argument("--file", required=True, help='JSON file: [{"date": "2026-12-14", "text": "..."}]')
    check = commands.add_parser("script-check", help="Problems with a day's script, as JSON")
    check.add_argument("--date", required=True)
    run = commands.add_parser("content-run", help="Record one run of a content schedule")
    run.add_argument("--job", required=True, choices=script_history.JOBS)
    run.add_argument("--status", required=True, choices=sorted(script_history.RUN_STATUSES))
    run.add_argument("--summary", required=True)
    ve = commands.add_parser("video-edit", help="Edit one folder of footage and submit it for approval")
    ve.add_argument("folder")
    ve.add_argument("--date", required=True, help="Day of the approved script, e.g. 2026-12-14")
    ve.add_argument("--overrides", default="", help="JSON of quick fixes, e.g. '{\"sub_size\": 72}'")
    ve.add_argument("--note", default="", help="The Director's revision note that led to this edit")
    vr = commands.add_parser("video-runs", help="Every video edit with its measurements, as JSON")
    vr.add_argument("--folder", default=None)
    qv = commands.add_parser("qc-video", help="Agent D: check a draft video version again")
    qv.add_argument("version_id", help="Version id as shown on the Dashboard, e.g. 1a2b3c4d-v2")
    qr = commands.add_parser("qc-reports", help="Agent D check reports, newest first, as JSON")
    qr.add_argument("--version", default="", help="Only this version id")
    lr = commands.add_parser("learning-run", help="Agent E: the weekly learning run")
    lr.add_argument("--date", help="Run as if today were this day (YYYY-MM-DD)")
    lr.add_argument("--no-send", action="store_true", help="Do not send Telegram")
    commands.add_parser("learning-report", help="Agent E: latest weekly report, as JSON")
    sr = commands.add_parser("style-rules", help="Confirmed style rules, as JSON")
    sr.add_argument("--kind", choices=["DIEN_DAT", "DUNG"])
    mi = commands.add_parser("metrics-import", help="Read one TikTok analytics CSV")
    mi.add_argument("--file", required=True)
    commands.add_parser("youtube-connect", help="Director: allow reading the YouTube channel's numbers")
    commands.add_parser("market-collect", help="Collect market data from allowed sources")
    facts = commands.add_parser("market-facts", help="Facts that may be quoted, as JSON")
    facts.add_argument("--commodity")
    facts.add_argument("--metric")
    facts.add_argument("--since", help="First period, e.g. 2026-12-01")
    commands.add_parser("market-attention", help="RAW and CONFLICT facts, as JSON")
    imp = commands.add_parser("market-import", help="Check numbers proposed from one document")
    imp.add_argument("source")
    imp.add_argument("url")
    imp.add_argument("candidates", help="JSON file: a list of candidate facts")
    bul = commands.add_parser("market-bulletin", help="Build and submit the weekly market bulletin")
    bul.add_argument("--week", help="Its Monday. Default: this week")
    commands.add_parser("market-sources", help="List market sources and their terms status")
    terms = commands.add_parser("market-source-terms", help="Director only: set a source's terms status")
    terms.add_argument("source")
    terms.add_argument("status", choices=[s.value for s in TermsStatus])
    terms.add_argument("--note", required=True)
    terms.add_argument("--by", required=True, help="The Director's username")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        paused = PAUSABLE_COMMANDS.get(args.command)
        if paused and agent_control.is_paused(db, paused):
            sys.exit(f"Agent '{paused}' đang tạm dừng (Bảng điều khiển, trang Agent). Bấm 'Bật lại' trước khi chạy.")
        if args.command == "script-feedback":
            today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
            print(json.dumps(scripts_to_rewrite(db, today), ensure_ascii=False, indent=2))
            return
        if args.command in ("script-history", "script-sheet-edit", "script-check", "content-run"):
            _content_command(db, args)
            return
        if args.command.startswith("video-"):
            _video_command(db, args)
            return
        if args.command.startswith("qc-"):
            _qc_command(db, args)
            return
        if args.command in ("learning-run", "learning-report", "style-rules", "metrics-import", "youtube-connect"):
            _learning_command(db, args)
            return
        if args.command.startswith("market-"):
            _market_command(db, args)
            return
        if args.command == "content-inputs":
            today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
            monday = date.fromisoformat(args.week) if args.week else today + timedelta(days=7 - today.weekday())
            print(json.dumps(inputs_for_week(db, monday), ensure_ascii=False, indent=2))
            return

        user = db.scalar(select(User).where(User.username == args.username))
        if user is None:
            sys.exit(f"No user named '{args.username}'. Run: python -m app.db.seed")
        is_agent = user.role in (UserRole.AGENT_SERVICE.value, UserRole.MARKET_DATA_AGENT.value)

        if args.command == "issue-agent-token":
            if not is_agent:
                sys.exit("Tokens can only be issued to agents; people log in with a password.")
            print(create_session(db, user, timedelta(days=args.days)))
            return

        if is_agent:
            sys.exit("Agents use tokens, not passwords.")
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Repeat password: "):
            sys.exit("Passwords do not match.")
        try:
            set_password(db, user, password)
        except ValueError as exc:
            sys.exit(str(exc))
        print(f"Password set for {user.username}.")


def _print(value) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _content_command(db, args) -> None:
    from pathlib import Path

    if args.command == "script-history":
        if not is_day(args.since):
            sys.exit("--since phải có dạng 2026-12-01.")
        _print(script_history.history(db, args.since))
    elif args.command == "script-sheet-edit":
        rows = json.loads(Path(args.file).read_text(encoding="utf-8-sig"))
        if not isinstance(rows, list):
            sys.exit('Tệp phải là danh sách [{"date": ..., "text": ...}].')
        _print(script_history.record_sheet_edits(db, rows))
    elif args.command == "script-check":
        if not is_day(args.date):
            sys.exit("--date phải có dạng 2026-12-14.")
        result = script_history.check_script(db, args.date)
        _print(result)
        if not result["ok"]:
            sys.exit(1)
    else:
        run = script_history.record_run(db, job=args.job, status=args.status, summary=args.summary)
        print(f"Đã ghi lần chạy {run.status} lên Bảng điều khiển.")


def _video_command(db, args) -> None:
    from app.video.service import VideoEditError, edit_video

    if args.command == "video-runs":
        from app.db.models import VideoEditRun

        query = select(VideoEditRun).order_by(VideoEditRun.created_at)
        if args.folder:
            query = query.where(VideoEditRun.folder_no == args.folder)
        _print([
            {"folder_no": r.folder_no, "script_date": r.script_date, "status": r.status,
             "asset_version_id": r.asset_version_id, "metrics": json.loads(r.metrics),
             "warnings": json.loads(r.warnings), "created_at": r.created_at.isoformat()}
            for r in db.scalars(query)
        ])
        return
    agent = db.scalar(select(User).where(User.username == "media_agent"))
    if agent is None:
        sys.exit("Chưa có tài khoản media_agent. Chạy: python -m app.db.seed")
    try:
        overrides = json.loads(args.overrides) if args.overrides else None
        print(f"Đang dựng VIDEO/Video gốc/{args.folder} theo kịch bản {args.date}... (vài phút)")
        run = edit_video(db, folder_no=args.folder, script_date=args.date, actor=agent,
                         overrides=overrides, revision_note=args.note)
    except (VideoEditError, ValueError) as exc:
        sys.exit(f"Không dựng được: {exc}")
    from app.qc.service import latest_report, report_out

    report = report_out(latest_report(db, run.asset_version_id)) if run.asset_version_id else None
    outcome = (report or {}).get("outcome")
    print({"SUBMITTED": "Agent Kiểm duyệt đã kiểm và gửi lên Bảng điều khiển, chờ Director duyệt.",
           "RETURNED": "Agent Kiểm duyệt trả lại video (có mục chặn). Xem phiếu trên Bảng điều khiển.",
           "ERROR": "Agent Kiểm duyệt không kiểm được; video vẫn là bản nháp. Xem phiếu."}.get(outcome, "Đã dựng."))
    _print({"metrics": json.loads(run.metrics), "warnings": json.loads(run.warnings),
            "qc": {k: report[k] for k in ("verdict", "outcome", "counts")} if report else None})


def _qc_command(db, args) -> None:
    from app.db.models import AssetVersion, QcReport
    from app.qc.service import QcError, check_version, report_out

    if args.command == "qc-reports":
        query = select(QcReport).order_by(QcReport.created_at.desc()).limit(50)
        if args.version:
            query = query.where(QcReport.version_id == args.version)
        _print([report_out(r) for r in db.scalars(query)])
        return
    asset = db.scalar(select(AssetVersion).where(AssetVersion.version_id == args.version_id))
    if asset is None:
        sys.exit(f"Không có phiên bản {args.version_id}.")
    try:
        print(f"Agent Kiểm duyệt đang kiểm {args.version_id}... (vài phút)")
        report = check_version(db, asset.id)
    except QcError as exc:
        sys.exit(f"Không kiểm được: {exc}")
    _print(report_out(report))


def _learning_command(db, args) -> None:
    from pathlib import Path

    from app.learning import metrics, rules, service

    if args.command == "style-rules":
        _print([rules.rule_out(db, r) for r in rules.active_rules(db, args.kind)])
        return
    if args.command == "learning-report":
        _print(service.latest_report(db))
        return
    if args.command == "youtube-connect":
        from app.notify import ENV_FILE, save_env

        try:
            metrics.youtube_connect(save_env, ENV_FILE)
        except metrics.MetricsError as exc:
            sys.exit(str(exc))
        return
    today = rules.today_vn()
    if args.command == "metrics-import":
        _print(metrics.import_tiktok_file(db, Path(args.file), today))
        return
    day = date.fromisoformat(args.date) if args.date else today
    report = service.run_week(db, day, send=not args.no_send)
    _print({"week_start": report["week_start"], "run": report["run"],
            "proposed": [r["code"] for r in report["proposed_this_week"]]})


READ_ONLY_MARKET_COMMANDS = {"market-facts", "market-attention", "market-sources"}


def _market_command(db, args) -> None:
    from pathlib import Path

    from app.market import bulletin, catalog, collector, query

    today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    if args.command not in READ_ONLY_MARKET_COMMANDS:  # reading the store never writes to it
        catalog.sync_catalog(db)
        bulletin.sync_approvals(db)
    if args.command == "market-collect":
        _print(collector.collect(db, today=today))
    elif args.command == "market-facts":
        _print(query.citable_facts(db, commodity=args.commodity, metric=args.metric, since=args.since))
    elif args.command == "market-attention":
        _print(query.facts_needing_attention(db))
    elif args.command == "market-import":
        rows = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
        _print(collector.import_document(db, source_code=args.source, url=args.url, candidates=rows))
    elif args.command == "market-bulletin":
        monday = date.fromisoformat(args.week) if args.week else bulletin.week_monday(today)
        item, created = bulletin.publish_bulletin(db, monday)
        print(("Đã gửi duyệt" if created else "Đã có từ trước") + f": bản tin tuần {item.week_start}")
        print(item.content)
    elif args.command == "market-sources":
        from app.market.models import MarketSource

        _print([
            {"code": s.code, "name": s.name, "terms_status": s.terms_status, "terms_note": s.terms_note}
            for s in db.scalars(select(MarketSource).order_by(MarketSource.code))
        ])
    elif args.command == "market-source-terms":
        from app.services.auth_service import end_session, login

        password = getpass.getpass(f"Mật khẩu của {args.by}: ")
        result = login(db, args.by, password)
        if result is None:
            sys.exit("Sai tài khoản hoặc mật khẩu.")
        token, user = result
        end_session(db, token)
        try:
            source = catalog.set_source_terms(
                db, actor=user, code=args.source, terms_status=args.status, note=args.note
            )
        except (PermissionError, LookupError) as exc:
            sys.exit(str(exc))
        print(f"{source.code}: {source.terms_status}")


if __name__ == "__main__":
    main()
