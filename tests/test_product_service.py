import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import DuplicateSkuError, ProductNotFoundError
from app.models.product import Product
from app.repositories.product import ProductRepository
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.product import ProductService, get_product_service


def sample() -> ProductCreate:
    return ProductCreate.model_validate(
        {"sku": "CAN-1", "name": "Caneca", "price": "12.30"}
    )


async def test_partial_update_and_deactivation() -> None:
    session = AsyncMock(spec=AsyncSession)
    repo = AsyncMock(spec=ProductRepository)
    product = Product(id=uuid4(), **sample().model_dump(), is_active=True)
    repo.get.return_value = product
    service = ProductService(session, repo)
    await service.update(product.id, ProductUpdate(name="Azul"))
    assert product.name == "Azul"
    assert product.price == sample().price
    await service.deactivate(product.id)
    assert product.is_active is False
    assert session.commit.await_count == 2


async def test_missing_product_rolls_back() -> None:
    session = AsyncMock(spec=AsyncSession)
    repo = AsyncMock(spec=ProductRepository)
    repo.get.return_value = None
    with pytest.raises(ProductNotFoundError):
        await ProductService(session, repo).deactivate(uuid4())
    session.rollback.assert_awaited_once()
    session.commit.assert_not_awaited()


async def test_unrelated_constraint_is_not_a_duplicate() -> None:
    session = AsyncMock(spec=AsyncSession)
    repo = AsyncMock(spec=ProductRepository)
    repo.save.side_effect = IntegrityError("insert", {}, ValueError())
    with pytest.raises(IntegrityError):
        await ProductService(session, repo).create(sample())
    session.rollback.assert_awaited_once()


async def test_concurrent_sku(
    session_maker: async_sessionmaker[AsyncSession],
) -> None:
    async def create() -> Product:
        async with session_maker() as session:
            return await get_product_service(session).create(sample())

    results = await asyncio.gather(create(), create(), return_exceptions=True)
    assert sum(isinstance(r, Product) for r in results) == 1
    assert sum(isinstance(r, DuplicateSkuError) for r in results) == 1
