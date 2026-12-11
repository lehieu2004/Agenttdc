"""Attack tests: every way we know of to get unapproved content past the Director."""
from app.db.models import ApprovalStatus


def make_task(client, actors, scope="image_poster_thumb") -> str:
    res = client.post(
        "/api/tasks",
        headers=actors["director_hdr"],
        json={"title": "Poster", "department_id": actors["dept_id"], "target_scope": scope},
    )
    assert res.status_code == 201
    return res.json()["id"]


def produce(client, actors, task_id) -> dict:
    res = client.post(f"/api/media/tasks/{task_id}/produce", headers=actors["agent_hdr"])
    assert res.status_code == 201
    return res.json()


def decide(client, actors, req_id, decision="APPROVED"):
    return client.post(
        f"/api/approvals/{req_id}/decide",
        headers=actors["director_hdr"],
        json={"decision": decision},
    )


def release(client, actors, req_id):
    return client.post(
        f"/api/approvals/{req_id}/release",
        headers=actors["director_hdr"],
        json={"requested_scope": "image_poster_thumb"},
    )


def download(client, actors, asset_id):
    return client.get(f"/api/media/assets/{asset_id}/download", headers=actors["director_hdr"])


def status_of(client, actors, req_id) -> str:
    rows = client.get("/api/approvals", headers=actors["director_hdr"]).json()
    return next(r["approval_status"] for r in rows if r["id"] == req_id)


def artifact_path(actors, uri):
    return actors["media_dir"] / uri.removeprefix("local://")


def test_new_version_never_overwrites_previous_file(client_and_actors) -> None:
    client, actors = client_and_actors
    task_id = make_task(client, actors)
    v1 = produce(client, actors, task_id)["asset_version"]
    v2 = produce(client, actors, task_id)["asset_version"]
    assert v1["artifact_uri"] != v2["artifact_uri"]


def test_new_version_supersedes_released_version(client_and_actors) -> None:
    client, actors = client_and_actors
    task_id = make_task(client, actors)
    v1 = produce(client, actors, task_id)
    req_id = v1["approval_request"]["id"]
    assert decide(client, actors, req_id).status_code == 200
    assert release(client, actors, req_id).status_code == 200

    produce(client, actors, task_id)
    assert status_of(client, actors, req_id) == ApprovalStatus.SUPERSEDED
    assert download(client, actors, v1["asset_version"]["id"]).status_code == 403


def test_outdated_pending_version_cannot_be_approved(client_and_actors) -> None:
    client, actors = client_and_actors
    task_id = make_task(client, actors)
    v1 = produce(client, actors, task_id)
    produce(client, actors, task_id)
    assert decide(client, actors, v1["approval_request"]["id"]).status_code == 409


def test_file_changed_after_approval_is_blocked(client_and_actors) -> None:
    client, actors = client_and_actors
    v1 = produce(client, actors, make_task(client, actors))
    req_id = v1["approval_request"]["id"]
    asset = v1["asset_version"]
    assert decide(client, actors, req_id).status_code == 200
    assert download(client, actors, asset["id"]).status_code == 200

    artifact_path(actors, asset["artifact_uri"]).write_bytes(b"tampered")
    assert download(client, actors, asset["id"]).status_code == 409
    assert release(client, actors, req_id).status_code == 409
    logs = client.get("/api/audit/logs", headers=actors["director_hdr"]).json()
    assert "ARTIFACT_INTEGRITY_FAILED" in [row["action"] for row in logs]


def test_file_changed_during_review_cannot_be_approved(client_and_actors) -> None:
    client, actors = client_and_actors
    v1 = produce(client, actors, make_task(client, actors))
    artifact_path(actors, v1["asset_version"]["artifact_uri"]).write_bytes(b"tampered")
    assert decide(client, actors, v1["approval_request"]["id"]).status_code == 409
    # The Director can still send it back.
    assert decide(client, actors, v1["approval_request"]["id"], "REVISION_REQUIRED").status_code == 200


def test_agent_cannot_register_foreign_or_reused_artifact(client_and_actors) -> None:
    client, actors = client_and_actors
    task_id = make_task(client, actors)
    existing = produce(client, actors, task_id)["asset_version"]["artifact_uri"]

    def register(uri):
        return client.post(
            f"/api/tasks/{task_id}/versions",
            headers=actors["agent_hdr"],
            json={"approval_scope": "image_poster_thumb", "artifact_uri": uri},
        ).status_code

    assert register(f"local://media/{task_id}/../../../.env") == 400
    assert register("local://.env") == 400
    assert register("s3://other-bucket/secret.png") == 400
    assert register(existing) == 409


def test_system_admin_cannot_create_director(client_and_actors) -> None:
    client, actors = client_and_actors
    payload = {"username": "fake_boss", "display_name": "Fake", "role": "HUMAN_DIRECTOR"}
    res = client.post("/api/org/users", headers=actors["admin_hdr"], json=payload)
    assert res.status_code == 403
    logs = client.get("/api/audit/logs", headers=actors["director_hdr"]).json()
    assert "DIRECTOR_CREATION_BLOCKED" in [row["action"] for row in logs]


def test_user_id_header_is_not_authentication(client_and_actors) -> None:
    client, actors = client_and_actors
    res = client.get("/api/tasks", headers={"X-User-Id": actors["director_id"]})
    assert res.status_code == 401


def test_user_ids_are_not_listed_without_login(client_and_actors) -> None:
    client, _ = client_and_actors
    assert client.get("/api/auth/dev-personas").status_code == 404
