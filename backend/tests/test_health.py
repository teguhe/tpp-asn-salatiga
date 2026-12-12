"""Test health-check & kontrak OpenAPI."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_healthz_container(client: TestClient) -> None:
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_health(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "ok"
    assert "version" in payload
    assert "timestamp" in payload


def test_openapi_contract_phase3(client: TestClient) -> None:
    response = client.get("/api/openapi.json")

    assert response.status_code == 200

    paths = set(response.json()["paths"])
    expected = {
        "/api/v1/auth/google-login",
        "/api/v1/auth/me",
        "/api/v1/settings/max-period",
        "/api/v1/settings/maintenance",
        "/api/v1/settings/telegram",
        "/api/v1/settings/telegram/test",
        "/api/v1/settings/parameters",
        "/api/v1/settings/parameters/{periode}",
        "/api/v1/settings/users",
        "/api/v1/settings/users/{user_id}",
        "/api/v1/settings/api-keys",
        "/api/v1/settings/api-keys/logs",
        "/api/v1/settings/api-keys/{key_id}/revoke",
        "/api/v1/settings/backup",
        "/api/v1/settings/backup/history",
        "/api/v1/settings/restore",
        "/api/v1/audit/activity-logs",
    }

    missing = expected - paths
    assert not missing, f"Endpoint belum terdaftar: {sorted(missing)}"


def test_protected_endpoint_requires_auth_when_mock_disabled(
    client: TestClient,
    monkeypatch: object,
) -> None:
    """Tanpa header & mock nonaktif, endpoint terproteksi wajib 401."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "firebase_mock_mode", False, raising=False)  # type: ignore[attr-defined]

    response = client.get("/api/v1/settings/max-period")

    assert response.status_code == 401
