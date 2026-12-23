from collections.abc import Callable
from uuid import uuid4

from fastapi.testclient import TestClient


def test_public_filters(client: TestClient, admin_headers: dict[str, str]) -> None:
    assert client.get("/products").json() == {"items": [], "next_cursor": None}

    def create(sku: str, name: str, price: str, stock: int) -> str:
        result = client.post(
            "/admin/products",
            headers=admin_headers,
            json={"sku": sku, "name": name, "price": price, "stock_quantity": stock},
        )
        assert result.status_code == 201
        return str(result.json()["id"])

    blue = create("AZU", "Caneca azul", "19.90", 1)
    red = create("VER", "Caneca 50%", "22.00", 0)
    hidden = create("OCU", "Caneca verde", "19.90", 1)
    create("PRA", "Prato", "19.90", 1)
    client.delete("/admin/products/" + hidden, headers=admin_headers)
    assert client.get("/products/" + hidden).status_code == 404
    assert client.get(f"/products/{uuid4()}").status_code == 404
    assert client.get("/products/" + red).json()["stock_quantity"] == 0
    result = client.get(
        "/products?q=CaNeCa&min_price=19.90&max_price=19.90&in_stock=true"
    )
    assert [p["id"] for p in result.json()["items"]] == [blue]
    for query in ("in_stock=false", "q=%25", "min_price=20"):
        items = client.get("/products?" + query).json()["items"]
        assert [p["id"] for p in items] == [red]


def test_cursor_with_ties_and_insertion(
    client: TestClient, db_execute: Callable[..., None]
) -> None:
    db_execute("""
        INSERT INTO products (id,sku,name,price,created_at)
        SELECT gen_random_uuid(),'SKU-'||n,'Caneca',10,'2025-01-01'
        FROM generate_series(1,23) n
    """)
    first = client.get("/products").json()
    assert len(first["items"]) == 20
    db_execute("""
        INSERT INTO products(id,sku,name,price)
        VALUES(gen_random_uuid(),'NEW','Nova',10)
    """)
    last = client.get("/products", params={"cursor": first["next_cursor"]}).json()
    assert last["next_cursor"] is None
    items = first["items"] + last["items"]
    assert {p["sku"] for p in items} == {f"SKU-{i}" for i in range(1, 24)}
    ids = [p["id"] for p in items]
    assert len(ids) == 23
    assert ids == sorted(ids, reverse=True)


def test_invalid_catalog_query(client: TestClient) -> None:
    for query in (
        "limit=0",
        "limit=101",
        "min_price=-1",
        "min_price=3&max_price=2",
        "cursor=!!!",
        "cursor=YQ==",
        "cursor=",
        "q=%00",
    ):
        assert client.get("/products?" + query).status_code == 422
