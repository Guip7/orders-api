from typing import Any

from fastapi.testclient import TestClient

from app.core.security import create_access_token, create_refresh_token

EMAIL = "ana@example.com"
PASSWORD = "supersecret"


def register(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> Any:
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> Any:
    return client.post("/auth/login", data={"username": email, "password": password})


def refresh(client: TestClient, token: str) -> Any:
    return client.post("/auth/refresh", json={"refresh_token": token})


def logout(client: TestClient, token: str) -> Any:
    return client.post("/auth/logout", json={"refresh_token": token})


# ---------- register ----------


def test_register_creates_user_without_exposing_password(client: TestClient) -> None:
    response = client.post(
        "/auth/register", json={"email": " Ana@Example.com ", "password": PASSWORD}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == EMAIL
    assert body["role"] == "customer"
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    register(client)

    response = client.post(
        "/auth/register", json={"email": "ANA@example.com", "password": PASSWORD}
    )

    assert response.status_code == 409


def test_register_validates_input(client: TestClient) -> None:
    bad_email = client.post("/auth/register", json={"email": "x", "password": PASSWORD})
    short_password = client.post(
        "/auth/register", json={"email": EMAIL, "password": "curta"}
    )

    assert bad_email.status_code == 422
    assert short_password.status_code == 422


# ---------- login ----------


def test_login_returns_token_pair(client: TestClient) -> None:
    register(client)

    response = login(client)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"] and body["refresh_token"]


def test_login_wrong_password_and_unknown_email_look_the_same(
    client: TestClient,
) -> None:
    register(client)

    wrong_password = login(client, password="errada1234")
    unknown_email = login(client, email="ninguem@example.com")

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.headers["www-authenticate"] == "Bearer"


# ---------- refresh ----------


def test_refresh_rotates_tokens(client: TestClient) -> None:
    register(client)
    first = login(client).json()

    response = refresh(client, first["refresh_token"])

    assert response.status_code == 200
    second = response.json()
    assert second["refresh_token"] != first["refresh_token"]
    assert refresh(client, second["refresh_token"]).status_code == 200


def test_reusing_a_rotated_refresh_token_revokes_the_whole_session(
    client: TestClient,
) -> None:
    register(client)
    first = login(client).json()
    second = refresh(client, first["refresh_token"]).json()

    reuse = refresh(client, first["refresh_token"])
    newest_is_dead_too = refresh(client, second["refresh_token"])

    assert reuse.status_code == 401
    assert newest_is_dead_too.status_code == 401


def test_refresh_rejects_access_token_and_garbage(client: TestClient) -> None:
    register(client)
    pair = login(client).json()

    assert refresh(client, pair["access_token"]).status_code == 401
    assert refresh(client, "isso-nao-e-um-jwt").status_code == 401


def test_refresh_rejects_valid_token_that_was_never_issued(
    client: TestClient,
) -> None:
    forged_but_signed = create_refresh_token("00000000-0000-0000-0000-000000000000")

    assert refresh(client, forged_but_signed).status_code == 401


# ---------- logout ----------


def test_logout_revokes_refresh_token(client: TestClient) -> None:
    register(client)
    pair = login(client).json()

    response = logout(client, pair["refresh_token"])

    assert response.status_code == 204
    assert refresh(client, pair["refresh_token"]).status_code == 401


def test_logout_is_idempotent(client: TestClient) -> None:
    register(client)
    pair = login(client).json()

    assert logout(client, pair["refresh_token"]).status_code == 204
    assert logout(client, pair["refresh_token"]).status_code == 204
    assert logout(client, "lixo").status_code == 204
    assert logout(client, create_access_token("x")).status_code == 204


def test_logout_keeps_other_sessions_alive(client: TestClient) -> None:
    register(client)
    phone = login(client).json()
    laptop = login(client).json()

    logout(client, phone["refresh_token"])

    assert refresh(client, laptop["refresh_token"]).status_code == 200
