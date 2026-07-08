from fastapi.testclient import TestClient


def test_liveness_and_readiness(client: TestClient) -> None:
    assert client.get("/api/v1/health/live").json() == {"status": "alive"}
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"


def test_metrics_and_security_headers(client: TestClient) -> None:
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "deployguard_http_requests_total" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"


def test_invalid_credentials_are_rejected(client: TestClient) -> None:
    response = client.post("/api/v1/auth/token", data={"username": "admin", "password": "wrong"})
    assert response.status_code == 401


def test_protected_endpoint_requires_token(client: TestClient) -> None:
    response = client.get("/api/v1/deployments")
    assert response.status_code == 401
