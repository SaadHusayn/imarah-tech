from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.helpers import API, DEFAULT_PASSWORD, signup

COOKIE = get_settings().refresh_cookie_name


def test_signup_creates_org_and_admin(client: TestClient) -> None:
    r = client.post(
        f"{API}/auth/signup",
        json={
            "full_name": "Saad",
            "email": "saad@example.com",
            "password": DEFAULT_PASSWORD,
            "company_name": "Demo Builders",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "org_admin"
    assert body["user"]["must_change_password"] is False
    assert body["user"]["organization"]["name"] == "Demo Builders"
    assert body["user"]["organization"]["timezone"] == "Asia/Karachi"
    assert COOKIE in r.cookies


def test_signup_duplicate_email_conflict(client: TestClient) -> None:
    signup(client, email="dup@example.com")
    r = client.post(
        f"{API}/auth/signup",
        json={
            "full_name": "X",
            "email": "DUP@example.com",  # citext: case-insensitive
            "password": DEFAULT_PASSWORD,
            "company_name": "Other",
        },
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EMAIL_TAKEN"


def test_signup_weak_password_rejected(client: TestClient) -> None:
    r = client.post(
        f"{API}/auth/signup",
        json={"full_name": "X", "email": "w@example.com", "password": "short", "company_name": "C"},
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_login_success_and_failure(client: TestClient) -> None:
    owner = signup(client)
    ok = client.post(f"{API}/auth/login", json={"email": owner.email, "password": DEFAULT_PASSWORD})
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == owner.email

    bad = client.post(f"{API}/auth/login", json={"email": owner.email, "password": "wrong-pass1"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "INVALID_CREDENTIALS"

    unknown = client.post(
        f"{API}/auth/login", json={"email": "nobody@example.com", "password": DEFAULT_PASSWORD}
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_protected_endpoint_requires_token(client: TestClient) -> None:
    assert client.get(f"{API}/me").status_code == 401
    r = client.get(f"{API}/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "INVALID_TOKEN"


def test_refresh_rotates_and_detects_reuse(client: TestClient) -> None:
    signup(client)
    first = client.cookies.get(COOKIE)
    assert first

    r1 = client.post(f"{API}/auth/refresh")
    assert r1.status_code == 200
    second = client.cookies.get(COOKIE)
    assert second and second != first

    # Replaying the old (rotated) token is treated as theft: the family is revoked.
    client.cookies.set(COOKIE, first, path=get_settings().refresh_cookie_path)
    replay = client.post(f"{API}/auth/refresh")
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "REFRESH_REUSED"

    client.cookies.set(COOKIE, second, path=get_settings().refresh_cookie_path)
    after = client.post(f"{API}/auth/refresh")
    assert after.status_code == 401


def test_refresh_without_cookie(client: TestClient) -> None:
    r = client.post(f"{API}/auth/refresh")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "REFRESH_INVALID"


def test_logout_revokes_refresh_token(client: TestClient) -> None:
    signup(client)
    token = client.cookies.get(COOKIE)
    assert client.post(f"{API}/auth/logout").status_code == 204
    client.cookies.set(COOKIE, token, path=get_settings().refresh_cookie_path)
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_change_password(client: TestClient) -> None:
    owner = signup(client)
    wrong = client.post(
        f"{API}/auth/change-password",
        headers=owner.headers,
        json={"current_password": "nope12345", "new_password": "NewPassw0rd"},
    )
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "WRONG_PASSWORD"

    ok = client.post(
        f"{API}/auth/change-password",
        headers=owner.headers,
        json={"current_password": DEFAULT_PASSWORD, "new_password": "NewPassw0rd"},
    )
    assert ok.status_code == 200
    login = client.post(f"{API}/auth/login", json={"email": owner.email, "password": "NewPassw0rd"})
    assert login.status_code == 200


def test_preferences(client: TestClient) -> None:
    owner = signup(client)
    r = client.patch(f"{API}/me/preferences", headers=owner.headers, json={"theme": "dark"})
    assert r.status_code == 200
    assert r.json()["preferences"]["theme"] == "dark"
