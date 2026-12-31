from fastapi.testclient import TestClient


def _register_and_headers(client: TestClient, email: str, password: str = "StrongPass123!"):
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": "Test User"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data, {"Authorization": f"Bearer {data['access_token']}"}


def test_health_check(client: TestClient):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_register_duplicate_email_rejected(client: TestClient):
    _register_and_headers(client, "alice@example.com")
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "ALICE@example.com", "password": "AnotherPassword1!"},
    )
    assert dup.status_code == 409


def test_login_and_me_flow(client: TestClient):
    _register_and_headers(client, "bob@example.com", "SecretPass123!")

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "wrong"},
    )
    assert bad.status_code == 401

    good = client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "SecretPass123!"},
    )
    assert good.status_code == 200
    token = good.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "bob@example.com"


def test_unauthenticated_access_blocked(client: TestClient):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/workspaces").status_code == 401


def test_workspace_crud_and_ownership_isolation(client: TestClient):
    _, alice_headers = _register_and_headers(client, "alice@example.com")
    _, bob_headers = _register_and_headers(client, "bob@example.com")

    # Alice gets default workspace on register
    alice_list = client.get("/api/v1/workspaces", headers=alice_headers)
    assert alice_list.status_code == 200
    assert len(alice_list.json()) == 1

    # Alice creates a custom workspace
    created = client.post(
        "/api/v1/workspaces",
        json={"name": "Retail Analytics", "description": "Q1–Q4 store sales"},
        headers=alice_headers,
    )
    assert created.status_code == 201
    ws_id = created.json()["id"]

    # Bob cannot read, update, or delete Alice's workspace
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=bob_headers).status_code == 404
    assert (
        client.patch(
            f"/api/v1/workspaces/{ws_id}",
            json={"name": "Hijacked"},
            headers=bob_headers,
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/workspaces/{ws_id}", headers=bob_headers).status_code == 404

    # Alice updates and deletes her workspace
    updated = client.patch(
        f"/api/v1/workspaces/{ws_id}",
        json={"name": "Retail Analytics 2026"},
        headers=alice_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Retail Analytics 2026"

    deleted = client.delete(f"/api/v1/workspaces/{ws_id}", headers=alice_headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/workspaces/{ws_id}", headers=alice_headers).status_code == 404


def test_login_brute_force_lockout(client: TestClient):
    _register_and_headers(client, "lockout@example.com", "CorrectPass123!")

    # 5 consecutive failed attempts should lock the account
    for _ in range(5):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "lockout@example.com", "password": "wrong-password"},
        )
        assert r.status_code == 401

    # 6th attempt is rejected with 429 even with the correct password
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "lockout@example.com", "password": "CorrectPass123!"},
    )
    assert locked.status_code == 429
    assert "too many failed" in locked.json()["detail"].lower()
