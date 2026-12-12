from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.models import Department, User, UserRole
from app.db.session import Base, get_db
from app.main import app
from app.services.auth_service import create_session


@pytest.fixture(autouse=True)
def no_real_database_from_notify(monkeypatch: pytest.MonkeyPatch) -> None:
    """app.notify saves sent scripts in the database; tests must never reach the real one."""
    from app import notify

    def unavailable():
        raise RuntimeError("no database in tests")

    monkeypatch.setattr(notify, "open_db", unavailable)


@pytest.fixture()
def client_and_actors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """API client on an in-memory DB and offline local storage, with one user per role."""
    media_dir = tmp_path / "media_artifacts"
    monkeypatch.setattr(settings, "local_media_dir", str(media_dir))
    monkeypatch.setattr(settings, "s3_endpoint", "http://127.0.0.1:1")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "telegram_bot_token", "")  # never message a real person

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    actors: dict = {"media_dir": media_dir, "session_factory": session_factory}
    with session_factory() as db:
        dept = Department(code="MEDIA", name="Media Production")
        db.add(dept)
        db.flush()
        actors["dept_id"] = dept.id
        for key, username, role in (
            ("director", "director", UserRole.HUMAN_DIRECTOR),
            ("admin", "sysadmin", UserRole.SYSTEM_ADMIN),
            ("agent", "media_agent", UserRole.AGENT_SERVICE),
        ):
            user = User(username=username, display_name=username, role=role.value)
            db.add(user)
            db.flush()
            actors[f"{key}_id"] = user.id
            actors[f"{key}_hdr"] = {"Authorization": f"Bearer {create_session(db, user)}"}
        db.commit()

    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, actors
    app.dependency_overrides.clear()
