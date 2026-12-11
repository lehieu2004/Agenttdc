"""Server-side account commands. Run from backend/:

    python -m app.cli set-password director
    python -m app.cli issue-agent-token media_agent --days 30
"""
import argparse
import getpass
import sys
from datetime import timedelta

from sqlalchemy import select

from app.db.models import User, UserRole
from app.db.session import Base, SessionLocal, engine
from app.services.auth_service import create_session, set_password


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    pw = commands.add_parser("set-password", help="Set the password of a human account")
    pw.add_argument("username")
    tk = commands.add_parser("issue-agent-token", help="Print a new token for an agent account")
    tk.add_argument("username")
    tk.add_argument("--days", type=int, default=30)
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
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
