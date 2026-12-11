import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.models import ApprovalStatus, Department, User, UserRole
from app.db.session import Base, get_db
from app.main import app


@pytest.fixture()
def media_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "local_media_dir", str(tmp_path / "media_artifacts"))
    # Force offline local storage fallback in unit test so tests stay fast and isolated
    monkeypatch.setattr(settings, "s3_endpoint", "http://127.0.0.1:1")

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    dept = Department(code="MEDIA", name="Media Production")
    db.add(dept)
    db.flush()

    director = User(username="director", display_name="Human Director", role=UserRole.HUMAN_DIRECTOR.value)
    agent = User(
        username="media_agent",
        display_name="Media Agent",
        role=UserRole.AGENT_SERVICE.value,
        department_id=dept.id,
    )
    db.add_all([director, agent])
    db.commit()
    db.refresh(dept)
    db.refresh(director)
    db.refresh(agent)
    db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, {"dept_id": dept.id, "director_id": director.id, "agent_id": agent.id}
    app.dependency_overrides.clear()


def test_produce_short_video_and_gate_download_until_approved(media_client) -> None:
    client, actors = media_client
    director_hdr = {"X-User-Id": actors["director_id"]}
    agent_hdr = {"X-User-Id": actors["agent_id"]}

    task_res = client.post(
        "/api/tasks",
        headers=director_hdr,
        json={
            "title": "TDC AI Short Intro",
            "description": "Vertical launch teaser",
            "department_id": actors["dept_id"],
            "target_scope": "short_video_vertical",
            "assigned_agent_code": "media_producer",
        },
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]

    produce_res = client.post(f"/api/media/tasks/{task_id}/produce", headers=agent_hdr)
    assert produce_res.status_code == 201
    payload = produce_res.json()
    asset = payload["asset_version"]
    req = payload["approval_request"]

    assert req["approval_status"] == ApprovalStatus.IN_REVIEW
    summary = json.loads(asset["summary"])
    assert summary["qc"]["qc_passed"] is True
    assert summary["qc"]["width"] == 1080
    assert summary["qc"]["height"] == 1920

    # Preview works while IN_REVIEW
    preview_res = client.get(f"/api/media/assets/{asset['id']}/preview", headers=director_hdr)
    assert preview_res.status_code == 200
    assert preview_res.headers["content-type"] == "video/mp4"
    assert len(preview_res.content) > 1000

    # Official download is BLOCKED while IN_REVIEW
    blocked_dl = client.get(f"/api/media/assets/{asset['id']}/download", headers=director_hdr)
    assert blocked_dl.status_code == 403

    # Human Director approves -> official download unlocks
    approve_res = client.post(
        f"/api/approvals/{req['id']}/decide",
        headers=director_hdr,
        json={"decision": ApprovalStatus.APPROVED, "note": "Approved vertical cut"},
    )
    assert approve_res.status_code == 200

    ok_dl = client.get(f"/api/media/assets/{asset['id']}/download", headers=director_hdr)
    assert ok_dl.status_code == 200
    assert "attachment;" in ok_dl.headers["content-disposition"]

    runs = client.get("/api/agents/runs", headers=director_hdr).json()
    assert len(runs) >= 1
    assert runs[0]["agent_code"] == "media_producer"
    assert runs[0]["status"] == "SUCCEEDED"


def test_produce_image_thumbnail_pipeline(media_client) -> None:
    client, actors = media_client
    director_hdr = {"X-User-Id": actors["director_id"]}
    agent_hdr = {"X-User-Id": actors["agent_id"]}

    task_res = client.post(
        "/api/tasks",
        headers=director_hdr,
        json={
            "title": "YouTube Cover Thumb",
            "description": "16:9 thumbnail",
            "department_id": actors["dept_id"],
            "target_scope": "image_poster_thumb",
        },
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]

    produce_res = client.post(f"/api/media/tasks/{task_id}/produce", headers=agent_hdr)
    assert produce_res.status_code == 201
    asset = produce_res.json()["asset_version"]
    summary = json.loads(asset["summary"])
    assert summary["qc"]["width"] == 1280
    assert summary["qc"]["height"] == 720
    assert summary["qc"]["codec"] == "png"


def test_generate_production_plan_uses_claude_and_strips_fences(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services import media_pipeline

    monkeypatch.setattr(settings, "anthropic_api_key", "sk-ant-test-key")
    monkeypatch.setattr(settings, "anthropic_model", "claude-sonnet-4-20250514")

    class FakeResp:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {
                "content": [
                    {
                        "text": '```json\n{"brief": "TDC Launch", "hook": "3s Hook", "script": []}\n```'
                    }
                ]
            }

    monkeypatch.setattr(media_pipeline.httpx, "post", lambda *args, **kwargs: FakeResp())
    plan, model_used = media_pipeline.generate_production_plan("Launch", "Desc", "short_video_vertical")
    assert model_used == "claude-sonnet-4-20250514"
    assert plan["brief"] == "TDC Launch"
    assert plan["target_scope"] == "short_video_vertical"
