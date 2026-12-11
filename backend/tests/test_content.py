import json

import pytest

from app.core.config import settings


@pytest.fixture()
def plan_dir(tmp_path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "content_plan_dir", str(tmp_path))
    return tmp_path


def test_director_reads_month_plan(client_and_actors, plan_dir) -> None:
    client, actors = client_and_actors
    plan = {"month": "2026-12", "items": [{"title": "Tiền mặt"}]}
    (plan_dir / "2026-12.json").write_text(json.dumps(plan), encoding="utf-8")
    assert client.get("/api/content/2026-12", headers=actors["director_hdr"]).json() == plan
    empty = client.get("/api/content/2027-01", headers=actors["director_hdr"]).json()
    assert empty == {"month": "2027-01", "items": []}


def test_month_plan_is_director_only_and_validated(client_and_actors, plan_dir) -> None:
    client, actors = client_and_actors
    assert client.get("/api/content/2026-12").status_code == 401
    assert client.get("/api/content/2026-12", headers=actors["agent_hdr"]).status_code == 403
    assert client.get("/api/content/2026-13", headers=actors["director_hdr"]).status_code == 422
