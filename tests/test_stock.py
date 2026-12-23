import asyncio
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import InsufficientStockError
from app.schemas.product import ProductCreate
from app.services.product import get_product_service

ITEM = {"sku": "CAN-AZUL", "name": "Caneca", "price": "29.90", "stock_quantity": 10}


def test_stock_permissions(
    client: TestClient, customer_headers: dict[str, str]
) -> None:
    url = f"/admin/products/{uuid4()}/stock-adjustments"
    assert client.post(url, json={"delta": 1}).status_code == 401
    denied = client.post(url, json={"delta": 1}, headers=customer_headers)
    assert denied.status_code == 403


def test_stock_rules(client: TestClient, admin_headers: dict[str, str]) -> None:
    client.headers.update(admin_headers)
    missing = f"/admin/products/{uuid4()}/stock-adjustments"
    assert client.post(missing, json={"delta": 1}).status_code == 404
    created = client.post("/admin/products", json=ITEM).json()
    path = "/admin/products/" + created["id"]
    url = path + "/stock-adjustments"
    for invalid in (0, False, 1.2, "2", 2147483648):
        assert client.post(url, json={"delta": invalid}).status_code == 422
    assert client.post(url, json={"delta": 5}).json()["stock_quantity"] == 15
    assert client.post(url, json={"delta": -2}).json()["stock_quantity"] == 13
    assert client.post(url, json={"delta": -14}).status_code == 409
    assert client.post(url, json={"delta": 2147483647}).status_code == 409
    assert client.get(path).json()["stock_quantity"] == 13


async def test_twenty_withdrawals_for_ten_units(
    session_maker: async_sessionmaker[AsyncSession],
) -> None:
    async with session_maker() as session:
        product = await get_product_service(session).create(
            ProductCreate.model_validate(ITEM)
        )

    async def withdraw() -> int | None:
        async with session_maker() as session:
            try:
                result = await get_product_service(session).adjust_stock(product.id, -1)
            except InsufficientStockError:
                return None
            return result.stock_quantity

    results = await asyncio.gather(*(withdraw() for _ in range(20)))
    assert results.count(None) == 10
    assert sorted(x for x in results if x is not None) == list(range(10))
    async with session_maker() as session:
        assert (await get_product_service(session).get(product.id)).stock_quantity == 0
