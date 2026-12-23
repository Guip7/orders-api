from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import BigInteger, cast, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product


class ProductRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, product: Product) -> None:
        self._session.add(product)
        await self._session.flush()

    async def get(self, product_id: UUID) -> Product | None:
        return await self._session.get(Product, product_id)

    async def list_all(self, limit: int, offset: int) -> list[Product]:
        query = (
            select(Product)
            .order_by(Product.created_at.desc(), Product.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(await self._session.scalars(query))

    async def adjust_stock(self, product_id: UUID, delta: int) -> Product | None:
        # A soma intermediária precisa caber mesmo quando o ajuste for recusado.
        balance = cast(Product.stock_quantity, BigInteger) + delta
        statement = (
            update(Product)
            .where(Product.id == product_id, balance.between(0, 2147483647))
            .values(stock_quantity=balance)
            .returning(Product)
            .execution_options(populate_existing=True, synchronize_session=False)
        )
        return await self._session.scalar(statement)

    async def list_active(
        self,
        *,
        q: str | None,
        min_price: Decimal | None,
        max_price: Decimal | None,
        in_stock: bool | None,
        before: tuple[datetime, UUID] | None,
        limit: int,
    ) -> list[Product]:
        query = select(Product).where(Product.is_active.is_(True))
        if q is not None:
            query = query.where(Product.name.icontains(q, autoescape=True))
        if min_price is not None:
            query = query.where(Product.price >= min_price)
        if max_price is not None:
            query = query.where(Product.price <= max_price)
        if in_stock is not None:
            query = query.where(
                Product.stock_quantity > 0 if in_stock else Product.stock_quantity == 0
            )
        if before is not None:
            query = query.where(tuple_(Product.created_at, Product.id) < before)
        query = query.order_by(Product.created_at.desc(), Product.id.desc()).limit(
            limit
        )
        return list(await self._session.scalars(query))
