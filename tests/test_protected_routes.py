import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient

from app.core.security import create_access_token, create_token

EMAIL = "ana@example.com"
PASSWORD = "supersecret"


def signup_and_login(client: TestClient, email: str = EMAIL) -> dict[str, Any]:
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    response = client.post(
        "/auth/login", data={"username": email, "password": PASSWORD}
    )
    body: dict[str, Any] = response.json()
    return body


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def make_admin(db_execute: Callable[..., None], email: str) -> None:
    db_execute("UPDATE users SET role = 'admin' WHERE email = :e", {"e": email})


# ---------- autenticação (401) ----------


def test_protected_route_without_token_returns_401(client: TestClient) -> None:
    response = client.get("/users/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_garbage_token_returns_401(client: TestClient) -> None:
    assert client.get("/users/me", headers=bearer("lixo")).status_code == 401


def test_valid_access_token_returns_current_user(client: TestClient) -> None:
    pair = signup_and_login(client)

    response = client.get("/users/me", headers=bearer(pair["access_token"]))

    assert response.status_code == 200
    assert response.json()["email"] == EMAIL
    assert "hashed_password" not in response.json()


def test_refresh_token_cannot_authenticate_requests(client: TestClient) -> None:
    pair = signup_and_login(client)

    response = client.get("/users/me", headers=bearer(pair["refresh_token"]))

    assert response.status_code == 401


def test_expired_access_token_returns_401(client: TestClient) -> None:
    expired = create_token(str(uuid.uuid4()), "access", timedelta(seconds=-1))

    assert client.get("/users/me", headers=bearer(expired)).status_code == 401


def test_token_of_unknown_user_returns_401(client: TestClient) -> None:
    ghost = create_access_token(str(uuid.uuid4()))

    assert client.get("/users/me", headers=bearer(ghost)).status_code == 401


def test_token_with_non_uuid_subject_returns_401(client: TestClient) -> None:
    weird = create_access_token("nao-e-um-uuid")

    assert client.get("/users/me", headers=bearer(weird)).status_code == 401


def test_deactivated_user_loses_access_immediately(
    client: TestClient, db_execute: Callable[..., None]
) -> None:
    pair = signup_and_login(client)
    headers = bearer(pair["access_token"])
    assert client.get("/users/me", headers=headers).status_code == 200

    db_execute("UPDATE users SET is_active = false WHERE email = :e", {"e": EMAIL})

    assert client.get("/users/me", headers=headers).status_code == 401


# ---------- autorização por papel (403) ----------


def test_customer_cannot_access_admin_route(client: TestClient) -> None:
    pair = signup_and_login(client)

    response = client.get("/users", headers=bearer(pair["access_token"]))

    assert response.status_code == 403


def test_admin_route_without_token_is_401_not_403(client: TestClient) -> None:
    assert client.get("/users").status_code == 401


def test_admin_can_list_users_with_pagination(
    client: TestClient, db_execute: Callable[..., None]
) -> None:
    signup_and_login(client, "b@example.com")
    signup_and_login(client, "c@example.com")
    admin = signup_and_login(client, "admin@example.com")
    make_admin(db_execute, "admin@example.com")
    headers = bearer(admin["access_token"])

    everyone = client.get("/users", headers=headers)
    first_page = client.get("/users", params={"limit": 2}, headers=headers)
    second_page = client.get(
        "/users", params={"limit": 2, "offset": 2}, headers=headers
    )

    assert everyone.status_code == 200
    assert len(everyone.json()) == 3
    assert len(first_page.json()) == 2
    assert len(second_page.json()) == 1


def test_role_change_takes_effect_with_the_same_token(
    client: TestClient, db_execute: Callable[..., None]
) -> None:
    pair = signup_and_login(client)
    headers = bearer(pair["access_token"])
    assert client.get("/users", headers=headers).status_code == 403

    make_admin(db_execute, EMAIL)

    assert client.get("/users", headers=headers).status_code == 200


def test_list_users_validates_pagination_params(
    client: TestClient, db_execute: Callable[..., None]
) -> None:
    admin = signup_and_login(client, "admin@example.com")
    make_admin(db_execute, "admin@example.com")

    response = client.get(
        "/users", params={"limit": 0}, headers=bearer(admin["access_token"])
    )

    assert response.status_code == 422


# ---------- documentação ----------


def test_openapi_declares_oauth2_security_scheme(client: TestClient) -> None:
    schemes = client.get("/openapi.json").json()["components"]["securitySchemes"]

    assert any(scheme["type"] == "oauth2" for scheme in schemes.values())
