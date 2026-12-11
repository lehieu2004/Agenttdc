"""Password login and opaque session tokens. Only hashes are stored."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuthSession, User, UserCredential
from app.services.audit_service import record_audit_log

SESSION_LIFETIME = timedelta(hours=12)
MAX_FAILED_LOGINS = 5
LOCKOUT = timedelta(minutes=15)
MIN_PASSWORD_LENGTH = 12


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)  # SQLite drops tzinfo


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)), bytes.fromhex(digest))


_DUMMY_HASH = hash_password(secrets.token_hex(16))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def set_password(db: Session, user: User, password: str) -> None:
    """Set a password and end every existing session of that user."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must have at least {MIN_PASSWORD_LENGTH} characters")
    cred = db.get(UserCredential, user.id)
    if cred is None:
        cred = UserCredential(user_id=user.id, password_hash="")
        db.add(cred)
    cred.password_hash = hash_password(password)
    cred.failed_attempts = 0
    cred.locked_until = None
    for session in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
        db.delete(session)
    _audit(db, user, "PASSWORD_SET")
    db.commit()


def create_session(db: Session, user: User, lifetime: timedelta = SESSION_LIFETIME) -> str:
    """Create a session and return its token. The token cannot be recovered later."""
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(user_id=user.id, token_hash=_token_hash(token), expires_at=_now() + lifetime))
    db.commit()
    return token


def login(db: Session, username: str, password: str) -> tuple[str, User] | None:
    """Return (token, user), or None for any failure without saying which."""
    user = db.scalar(select(User).where(User.username == username))
    cred = db.get(UserCredential, user.id, with_for_update=True) if user else None
    password_ok = verify_password(password, cred.password_hash if cred else _DUMMY_HASH)
    if user is None or cred is None or not user.is_active:
        return None

    if cred.locked_until is not None:
        if _as_utc(cred.locked_until) > _now():
            _audit(db, user, "LOGIN_BLOCKED_LOCKED")
            db.commit()
            return None
        cred.locked_until = None
        cred.failed_attempts = 0

    if not password_ok:
        cred.failed_attempts += 1
        if cred.failed_attempts >= MAX_FAILED_LOGINS:
            cred.locked_until = _now() + LOCKOUT
        _audit(db, user, "LOGIN_FAILED")
        db.commit()
        return None

    cred.failed_attempts = 0
    _audit(db, user, "LOGIN_SUCCEEDED")
    return create_session(db, user), user


def resolve_session(db: Session, token: str) -> User | None:
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
    if session is None or _as_utc(session.expires_at) <= _now():
        return None
    user = db.get(User, session.user_id)
    return user if user is not None and user.is_active else None


def end_session(db: Session, token: str) -> None:
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == _token_hash(token)))
    if session is not None:
        db.delete(session)
        db.commit()


def _audit(db: Session, user: User, action: str) -> None:
    record_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role,
        action=action,
        resource_type="user",
        resource_id=user.id,
    )
