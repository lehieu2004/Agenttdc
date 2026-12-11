from datetime import timedelta

import pytest

from app.db.models import User
from app.services import auth_service

PASSWORD = "correct-horse-battery"


@pytest.fixture()
def director_with_password(client_and_actors):
    client, actors = client_and_actors
    with actors["session_factory"]() as db:
        auth_service.set_password(db, db.get(User, actors["director_id"]), PASSWORD)
    return client, actors


def login(client, password=PASSWORD, username="director"):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_login_then_logout(director_with_password) -> None:
    client, _ = director_with_password
    res = login(client)
    assert res.status_code == 200
    headers = {"Authorization": f"Bearer {res.json()['token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "HUMAN_DIRECTOR"
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_wrong_unknown_and_passwordless_logins_fail(director_with_password) -> None:
    client, _ = director_with_password
    assert login(client, "wrong").status_code == 401
    assert login(client, username="nobody").status_code == 401
    assert login(client, "", username="sysadmin").status_code == 401


def test_account_locks_after_repeated_failures(director_with_password) -> None:
    client, _ = director_with_password
    for _ in range(auth_service.MAX_FAILED_LOGINS):
        assert login(client, "wrong").status_code == 401
    assert login(client).status_code == 401


def test_lock_expires(director_with_password, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _ = director_with_password
    monkeypatch.setattr(auth_service, "LOCKOUT", timedelta(seconds=-1))
    for _ in range(auth_service.MAX_FAILED_LOGINS):
        login(client, "wrong")
    assert login(client).status_code == 200


def test_expired_session_is_rejected(client_and_actors) -> None:
    client, actors = client_and_actors
    with actors["session_factory"]() as db:
        user = db.get(User, actors["director_id"])
        token = auth_service.create_session(db, user, timedelta(seconds=-1))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_password_change_ends_old_sessions(client_and_actors) -> None:
    client, actors = client_and_actors
    assert client.get("/api/auth/me", headers=actors["director_hdr"]).status_code == 200
    with actors["session_factory"]() as db:
        user = db.get(User, actors["director_id"])
        with pytest.raises(ValueError):
            auth_service.set_password(db, user, "short")
        auth_service.set_password(db, user, PASSWORD)
    assert client.get("/api/auth/me", headers=actors["director_hdr"]).status_code == 401
