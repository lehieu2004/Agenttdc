"""Server-side account commands. Run from backend/:

    python -m app.cli set-password admin
    python -m app.cli issue-agent-token media_agent --days 30
    python -m app.cli script-feedback    list the scripts the Director wants rewritten
    python -m app.cli content-inputs     list the ideas the Director sent for next week
"""
import argparse
import getpass
import json
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.db.models import User, UserRole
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
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if args.command == "script-feedback":
            today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
            print(json.dumps(scripts_to_rewrite(db, today), ensure_ascii=False, indent=2))
            return
        if args.command == "content-inputs":
            today = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date()
            monday = date.fromisoformat(args.week) if args.week else today + timedelta(days=7 - today.weekday())
            print(json.dumps(inputs_for_week(db, monday), ensure_ascii=False, indent=2))
            return

        user = db.scalar(select(User).where(User.username == args.username))
        if user is None:
            sys.exit(f"No user named '{args.username}'. Run: python -m app.db.seed")
        is_agent = user.role == UserRole.AGENT_SERVICE.value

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


if __name__ == "__main__":
    main()
