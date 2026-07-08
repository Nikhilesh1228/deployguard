from fastapi.testclient import TestClient


def test_incident_lifecycle(client: TestClient, auth_headers: dict[str, str]) -> None:
    payload = {
        "title": "Elevated checkout error rate",
        "description": "5xx responses exceeded the alert threshold for ten minutes.",
        "severity": "sev2",
        "service_name": "payments-api",
    }
    created = client.post("/api/v1/incidents", json=payload, headers=auth_headers)
    assert created.status_code == 201
    incident_id = created.json()["id"]
    assert created.json()["status"] == "open"

    acknowledged = client.post(f"/api/v1/incidents/{incident_id}/acknowledge", headers=auth_headers)
    assert acknowledged.status_code == 200
    assert acknowledged.json()["status"] == "acknowledged"
    assert acknowledged.json()["owner"] == "admin"

    resolved = client.post(f"/api/v1/incidents/{incident_id}/resolve", headers=auth_headers)
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    listing = client.get(
        "/api/v1/incidents", params={"incident_status": "resolved"}, headers=auth_headers
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1


def test_incident_rejects_duplicate_resolution(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = client.post(
        "/api/v1/incidents",
        json={
            "title": "Queue lag is increasing",
            "description": "Consumer lag crossed the SLO threshold.",
            "severity": "sev3",
            "service_name": "events-worker",
        },
        headers=auth_headers,
    ).json()
    endpoint = f"/api/v1/incidents/{created['id']}/resolve"
    assert client.post(endpoint, headers=auth_headers).status_code == 200
    assert client.post(endpoint, headers=auth_headers).status_code == 409
