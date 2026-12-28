from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def _register(client: TestClient, email: str, password: str = "StrongPass123!", full_name: str = "User"):
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return data["user"], {"Authorization": f"Bearer {data['access_token']}"}


def _promote_admin(db: Session, email: str):
    user = db.scalar(select(User).where(User.email == email.lower()))
    assert user is not None
    user.role = "admin"
    db.commit()


def test_non_admin_blocked_from_admin_endpoints(client: TestClient):
    _, user_headers = _register(client, "regular@example.com")
    assert client.get("/api/v1/admin/overview", headers=user_headers).status_code == 403
    assert client.get("/api/v1/admin/users", headers=user_headers).status_code == 403
    assert client.get("/api/v1/admin/reset-requests", headers=user_headers).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=user_headers).status_code == 403


def test_admin_user_control_suspend_and_temp_password(client: TestClient, db_session: Session):
    _, admin_headers = _register(client, "admin@example.com", full_name="Admin")
    _promote_admin(db_session, "admin@example.com")
    target_user, target_headers = _register(client, "member@example.com", full_name="Member")

    ov = client.get("/api/v1/admin/overview", headers=admin_headers)
    assert ov.status_code == 200
    assert ov.json()["total_users"] == 2
    assert ov.json()["admin_users"] == 1

    # Suspend user -> blocks both existing token and new login
    susp = client.patch(
        f"/api/v1/admin/users/{target_user['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert susp.status_code == 200
    assert client.get("/api/v1/auth/me", headers=target_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "member@example.com", "password": "StrongPass123!"},
        ).status_code
        == 403
    )

    # Reactivate & change role to viewer
    react = client.patch(
        f"/api/v1/admin/users/{target_user['id']}",
        headers=admin_headers,
        json={"is_active": True, "role": "viewer"},
    )
    assert react.status_code == 200
    assert react.json()["role"] == "viewer"

    # Admin sets temporary password -> must_change_password=True
    tmp = client.post(
        f"/api/v1/admin/users/{target_user['id']}/reset-password",
        headers=admin_headers,
        json={"mode": "temp_password"},
    )
    assert tmp.status_code == 200
    temp_pw = tmp.json()["temp_password"]

    login_tmp = client.post(
        "/api/v1/auth/login",
        json={"email": "member@example.com", "password": temp_pw},
    )
    assert login_tmp.status_code == 200
    assert login_tmp.json()["user"]["must_change_password"] is True
    tmp_headers = {"Authorization": f"Bearer {login_tmp.json()['access_token']}"}

    # User changes own password -> clears must_change_password
    chg = client.post(
        "/api/v1/auth/change-password",
        headers=tmp_headers,
        json={"current_password": temp_pw, "new_password": "BrandNewPassword99!"},
    )
    assert chg.status_code == 200
    assert chg.json()["must_change_password"] is False


def test_admin_assisted_forgot_password_one_time_token_flow(
    client: TestClient, db_session: Session
):
    _, admin_headers = _register(client, "boss@example.com", full_name="Boss")
    _promote_admin(db_session, "boss@example.com")
    _register(client, "forgot@example.com", full_name="Forgetful")

    # 1. User submits forgot-password request (neutral message for both real & fake emails)
    r1 = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "forgot@example.com", "note": "Need access for viva"},
    )
    r_fake = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "nobody@example.com"},
    )
    assert r1.status_code == 200
    assert r_fake.status_code == 200
    assert r1.json()["message"] == r_fake.json()["message"]

    # 2. Admin views pending request and issues a one-time reset token
    reqs = client.get("/api/v1/admin/reset-requests", headers=admin_headers).json()
    assert len(reqs) == 1
    assert reqs[0]["email"] == "forgot@example.com"
    assert reqs[0]["status"] == "pending"

    issued = client.post(
        f"/api/v1/admin/reset-requests/{reqs[0]['id']}/issue-token",
        headers=admin_headers,
    )
    assert issued.status_code == 200
    token = issued.json()["token"]

    # 3. User resets password with the one-time token
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "RecoveredPassword123!"},
    )
    assert reset.status_code == 200

    # 4. Token cannot be reused
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "AnotherPassword456!"},
    )
    assert reuse.status_code == 400

    # 5. User logs in with the new password
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "forgot@example.com", "password": "RecoveredPassword123!"},
    )
    assert login.status_code == 200

    # 6. Audit logs record the lifecycle
    logs = client.get("/api/v1/admin/audit-logs", headers=admin_headers).json()
    event_types = {entry["event_type"] for entry in logs}
    assert "auth.password_reset_requested" in event_types
    assert "admin.reset_token_issued" in event_types
    assert "auth.password_reset_completed" in event_types
