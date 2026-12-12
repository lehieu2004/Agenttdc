"""Server-side account commands. Run from backend/:

    python -m app.cli set-password admin
    python -m app.cli issue-agent-token media_agent --days 30
    python -m app.cli script-feedback    list the scripts the Director wants rewritten
    python -m app.cli content-inputs     list the ideas the Director sent for next week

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
from app.services.script_service import inputs_for_week, scripts_to_rewrite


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
        if args.command == "script-feedback":
            today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
            print(json.dumps(scripts_to_rewrite(db, today), ensure_ascii=False, indent=2))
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
