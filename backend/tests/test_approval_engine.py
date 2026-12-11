from app.db.models import ApprovalStatus


def _store(actors, task_id: str, name: str) -> str:
    path = actors["media_dir"] / "media" / task_id / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(name.encode())
    return f"local://media/{task_id}/{name}"


def test_unauthenticated_access_is_blocked(client_and_actors) -> None:
    client, _ = client_and_actors
    res = client.get("/api/tasks")
    assert res.status_code == 401


def test_approval_engine_enforces_rbac_scope_and_superseding(client_and_actors) -> None:
    client, actors = client_and_actors
    director_hdr = actors["director_hdr"]
    admin_hdr = actors["admin_hdr"]
    agent_hdr = actors["agent_hdr"]

    # 1. Create task and v1 draft as agent
    task_res = client.post(
        "/api/tasks",
        headers=director_hdr,
        json={
            "title": "TikTok Launch Reel",
            "description": "15s product teaser",
            "department_id": actors["dept_id"],
            "target_scope": "short_video_vertical",
            "assigned_agent_code": "media_producer",
        },
    )
    assert task_res.status_code == 201
    task_id = task_res.json()["id"]

    v1_res = client.post(
        f"/api/tasks/{task_id}/versions",
        headers=agent_hdr,
        json={
            "approval_scope": "short_video_vertical",
            "artifact_uri": _store(actors, task_id, "reel-v1.mp4"),
            "summary": "Initial 9:16 cut",
        },
    )
    assert v1_res.status_code == 201
    v1_req = v1_res.json()["approval_request"]
    assert v1_req["approval_status"] == ApprovalStatus.DRAFT
    assert v1_req["version_id"].endswith("-v1")

    # 2. Submit v1 to IN_REVIEW
    sub_res = client.post(
        f"/api/approvals/{v1_req['id']}/submit",
        headers=agent_hdr,
        json={"note": "QC passed"},
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["approval_status"] == ApprovalStatus.IN_REVIEW

    # 3. Agent CANNOT self-approve
    agent_approve = client.post(
        f"/api/approvals/{v1_req['id']}/decide",
        headers=agent_hdr,
        json={"decision": ApprovalStatus.APPROVED, "note": "self-approve"},
    )
    assert agent_approve.status_code == 403

    # 4. System Admin CANNOT approve content (role separation)
    admin_approve = client.post(
        f"/api/approvals/{v1_req['id']}/decide",
        headers=admin_hdr,
        json={"decision": ApprovalStatus.APPROVED, "note": "admin override"},
    )
    assert admin_approve.status_code == 403

    # 5. Cannot release before APPROVED (fail-closed)
    premature_release = client.post(
        f"/api/approvals/{v1_req['id']}/release",
        headers=director_hdr,
        json={"requested_scope": "short_video_vertical"},
    )
    assert premature_release.status_code == 403

    # 6. Human Director approves v1
    dir_approve = client.post(
        f"/api/approvals/{v1_req['id']}/decide",
        headers=director_hdr,
        json={"decision": ApprovalStatus.APPROVED, "note": "Looks good"},
    )
    assert dir_approve.status_code == 200
    approved_v1 = dir_approve.json()
    assert approved_v1["approval_status"] == ApprovalStatus.APPROVED
    assert approved_v1["approved_by_id"] == actors["director_id"]
    assert approved_v1["approved_at"] is not None

    # 7. Scope mismatch blocks release (TikTok approval != YouTube release)
    bad_scope_release = client.post(
        f"/api/approvals/{v1_req['id']}/release",
        headers=director_hdr,
        json={"requested_scope": "long_video_landscape"},
    )
    assert bad_scope_release.status_code == 403

    # 8. Creating v2 supersedes approved v1
    v2_res = client.post(
        f"/api/tasks/{task_id}/versions",
        headers=agent_hdr,
        json={
            "approval_scope": "short_video_vertical",
            "artifact_uri": _store(actors, task_id, "reel-v2.mp4"),
            "summary": "Updated captions",
        },
    )
    assert v2_res.status_code == 201
    v2_req = v2_res.json()["approval_request"]
    assert v2_req["version_id"].endswith("-v2")

    all_reqs = client.get("/api/approvals", headers=director_hdr).json()
    v1_after = next(r for r in all_reqs if r["id"] == v1_req["id"])
    assert v1_after["approval_status"] == ApprovalStatus.SUPERSEDED

    # 9. Submit, approve, and release v2 for matching scope
    assert (
        client.post(
            f"/api/approvals/{v2_req['id']}/submit",
            headers=agent_hdr,
            json={"note": "v2 ready"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/approvals/{v2_req['id']}/decide",
            headers=director_hdr,
            json={"decision": ApprovalStatus.APPROVED, "note": "Approved v2"},
        ).status_code
        == 200
    )
    rel_res = client.post(
        f"/api/approvals/{v2_req['id']}/release",
        headers=director_hdr,
        json={"requested_scope": "short_video_vertical"},
    )
    assert rel_res.status_code == 200
    assert rel_res.json()["approval_status"] == ApprovalStatus.RELEASED

    # Verify audit logs captured denied attempts
    audit_actions = [row["action"] for row in client.get("/api/audit/logs", headers=director_hdr).json()]
    assert "UNAUTHORIZED_APPROVAL_ATTEMPT" in audit_actions
    assert "SCOPE_MISMATCH_BLOCKED" in audit_actions
    assert "ASSET_RELEASED" in audit_actions
