from uuid import UUID

from sqlalchemy import BigInteger, cast, select, update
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
