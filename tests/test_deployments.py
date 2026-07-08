from fastapi.testclient import TestClient


def create_and_complete(
    client: TestClient,
    headers: dict[str, str],
    payload: dict[str, object],
    *,
    succeeded: bool,
) -> dict[str, object]:
    created = client.post("/api/v1/deployments", json=payload, headers=headers)
    assert created.status_code == 201
    deployment_id = created.json()["id"]
    assert (
        client.post(f"/api/v1/deployments/{deployment_id}/approve", headers=headers).status_code
        == 200
    )
    assert (
        client.post(f"/api/v1/deployments/{deployment_id}/start", headers=headers).status_code
        == 200
    )
    completed = client.post(
        f"/api/v1/deployments/{deployment_id}/complete",
        json={"succeeded": succeeded},
        headers=headers,
    )
    assert completed.status_code == 200
    return completed.json()


def test_deployment_lifecycle(
    client: TestClient, auth_headers: dict[str, str], deployment_payload: dict[str, object]
) -> None:
    completed = create_and_complete(client, auth_headers, deployment_payload, succeeded=True)
    assert completed["status"] == "succeeded"
    assert completed["approved_by"] == "admin"
    assert completed["started_at"] is not None
    assert completed["finished_at"] is not None

    listing = client.get("/api/v1/deployments", headers=auth_headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["metadata"] == {"team": "platform"}


def test_invalid_transition_returns_conflict(
    client: TestClient, auth_headers: dict[str, str], deployment_payload: dict[str, object]
) -> None:
    created = client.post(
        "/api/v1/deployments", json=deployment_payload, headers=auth_headers
    ).json()
    response = client.post(f"/api/v1/deployments/{created['id']}/start", headers=auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"] == "Deployment must be approved before start"


def test_rollback_uses_previous_successful_version(
    client: TestClient, auth_headers: dict[str, str], deployment_payload: dict[str, object]
) -> None:
    stable = create_and_complete(client, auth_headers, deployment_payload, succeeded=True)
    broken_payload = {
        **deployment_payload,
        "version": "1.5.0",
        "commit_sha": "f1e2d3c4b5a69788",
        "change_summary": "Risky payment gateway upgrade",
    }
    broken = create_and_complete(client, auth_headers, broken_payload, succeeded=False)

    response = client.post(f"/api/v1/deployments/{broken['id']}/rollback", headers=auth_headers)
    assert response.status_code == 201
    rollback = response.json()
    assert rollback["version"] == stable["version"]
    assert rollback["rollback_of_id"] == broken["id"]
    assert rollback["status"] == "pending"


def test_dashboard_summarizes_deployments(
    client: TestClient, auth_headers: dict[str, str], deployment_payload: dict[str, object]
) -> None:
    create_and_complete(client, auth_headers, deployment_payload, succeeded=True)
    failed_payload = {**deployment_payload, "version": "1.4.1", "commit_sha": "b" * 12}
    create_and_complete(client, auth_headers, failed_payload, succeeded=False)

    dashboard = client.get("/api/v1/dashboard", headers=auth_headers)
    assert dashboard.status_code == 200
    body = dashboard.json()
    assert body["total_deployments"] == 2
    assert body["successful_deployments"] == 1
    assert body["failed_deployments"] == 1
    assert body["deployment_success_rate"] == 50.0
