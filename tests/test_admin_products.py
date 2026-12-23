from uuid import uuid4

from fastapi.testclient import TestClient

BASE = "/admin/products"
ITEM = {"sku": "CAN-AZUL", "name": "Caneca", "price": "29.90", "stock_quantity": 10}


def test_admin_only(client: TestClient, customer_headers: dict[str, str]) -> None:
    url = f"{BASE}/{uuid4()}"
    for method, path in (
        ("GET", BASE),
        ("POST", BASE),
        ("GET", url),
        ("PATCH", url),
        ("DELETE", url),
    ):
        assert client.request(method, path).status_code == 401
        assert client.request(method, path, headers=customer_headers).status_code == 403


def test_product_lifecycle(client: TestClient, admin_headers: dict[str, str]) -> None:
    client.headers.update(admin_headers)
    created = client.post(BASE, json=ITEM)
    assert created.status_code == 201
    assert created.json()["price"] == "29.90"
    assert client.post(BASE, json=ITEM).status_code == 409
    url = BASE + "/" + created.json()["id"]
    assert client.get(url).json() == created.json()
    updated = client.patch(url, json={"price": "24.90", "description": "Azul"})
    assert updated.json() == {**created.json(), "price": "24.90", "description": "Azul"}
    assert client.patch(url, json={"description": None}).json()["description"] is None
    removed = client.delete(url)
    assert removed.status_code == 204
    assert removed.content == b""
    assert client.get(url).json()["is_active"] is False
    assert client.get(BASE).json() == [client.get(url).json()]
    assert client.patch(url, json={"is_active": True}).json()["is_active"] is True


def test_invalid_and_missing(client: TestClient, admin_headers: dict[str, str]) -> None:
    client.headers.update(admin_headers)
    missing = f"{BASE}/{uuid4()}"
    assert client.get(missing).status_code == 404
    assert client.patch(missing, json={"name": "A"}).status_code == 404
    assert client.delete(missing).status_code == 404
    assert client.post(BASE, json={**ITEM, "price": -1}).status_code == 422
    url = BASE + "/" + client.post(BASE, json=ITEM).json()["id"]
    for patch in (
        {"price": None},
        {"name": None},
        {"is_active": None},
        {"stock_quantity": 3},
        {"sku": "NEW"},
    ):
        assert client.patch(url, json=patch).status_code == 422
    assert client.get(url).json()["stock_quantity"] == 10
