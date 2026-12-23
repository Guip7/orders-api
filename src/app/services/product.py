from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionDep
from app.core.exceptions import (
    DuplicateSkuError,
    InsufficientStockError,
    ProductNotFoundError,
    StockLimitError,
)
from app.models.product import Product
from app.repositories.product import ProductRepository
from app.schemas.product import (
    CatalogPage,
    CatalogQuery,
    ProductCreate,
    ProductRead,
    ProductUpdate,
)
from app.services.catalog_cursor import decode_cursor, encode_cursor


class ProductService:
    def __init__(self, session: AsyncSession, repository: ProductRepository) -> None:
        self._session = session
        self._repository = repository

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[None]:
        # A autenticação pode já ter iniciado a transação nesta sessão.
        try:
            yield
            await self._session.commit()
        except Exception:
            await self._session.rollback()
            raise

    async def create(self, data: ProductCreate) -> Product:
        product = Product(**data.model_dump())
        try:
            async with self._transaction():
                await self._repository.save(product)
        except IntegrityError as exc:
            # O adaptador asyncpg preserva a exceção original em __cause__.
            cause = exc.orig.__cause__ if exc.orig else None
            if getattr(cause, "constraint_name", None) == "ix_products_sku":
                raise DuplicateSkuError from exc
            raise
        return product

    async def get(self, product_id: UUID) -> Product:
        product = await self._repository.get(product_id)
        if product is None:
            raise ProductNotFoundError
        return product

    async def list_all(self, limit: int, offset: int) -> list[Product]:
        return await self._repository.list_all(limit, offset)

    async def update(self, product_id: UUID, data: ProductUpdate) -> Product:
        async with self._transaction():
            product = await self.get(product_id)
            for field, value in data.model_dump(exclude_unset=True).items():
                setattr(product, field, value)
            await self._repository.save(product)
        return product

    async def adjust_stock(self, product_id: UUID, delta: int) -> Product:
        async with self._transaction():
            product = await self._repository.adjust_stock(product_id, delta)
            if product is None:
                # Só consultamos a existência se o UPDATE não alterou nenhuma linha.
                await self.get(product_id)
                if delta < 0:
                    raise InsufficientStockError
                raise StockLimitError
            return product

    async def get_active(self, product_id: UUID) -> Product:
        product = await self.get(product_id)
        if not product.is_active:
            raise ProductNotFoundError
        return product

    async def catalog(self, filters: CatalogQuery) -> CatalogPage:
        before = decode_cursor(filters.cursor) if filters.cursor is not None else None
        # Uma linha extra indica se existe outra página sem contar todo o catálogo.
        rows = await self._repository.list_active(
            q=filters.q,
            min_price=filters.min_price,
            max_price=filters.max_price,
            in_stock=filters.in_stock,
            before=before,
            limit=filters.limit + 1,
        )
        items = [ProductRead.model_validate(row) for row in rows[: filters.limit]]
        cursor = None
        if len(rows) > filters.limit:
            cursor = encode_cursor(items[-1].created_at, items[-1].id)
        return CatalogPage(items=items, next_cursor=cursor)

    async def deactivate(self, product_id: UUID) -> None:
        await self.update(product_id, ProductUpdate(is_active=False))


def get_product_service(session: SessionDep) -> ProductService:
    return ProductService(session, ProductRepository(session))


ProductServiceDep = Annotated[ProductService, Depends(get_product_service)]
