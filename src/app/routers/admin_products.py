from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.deps import require_admin
from app.schemas.product import (
    ProductCreate,
    ProductRead,
    ProductUpdate,
    StockAdjustment,
)
from app.services.product import ProductServiceDep

router = APIRouter(
    prefix="/admin/products",
    tags=["Admin · Produtos"],
    dependencies=[Depends(require_admin)],
)


@router.post("", status_code=201)
async def create_product(
    data: ProductCreate, service: ProductServiceDep
) -> ProductRead:
    return ProductRead.model_validate(await service.create(data))


@router.get("")
async def list_products(
    service: ProductServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ProductRead]:
    products = await service.list_all(limit, offset)
    return [ProductRead.model_validate(product) for product in products]


@router.get("/{product_id}")
async def get_product(product_id: UUID, service: ProductServiceDep) -> ProductRead:
    return ProductRead.model_validate(await service.get(product_id))


@router.patch("/{product_id}")
async def update_product(
    product_id: UUID, data: ProductUpdate, service: ProductServiceDep
) -> ProductRead:
    return ProductRead.model_validate(await service.update(product_id, data))


@router.delete("/{product_id}", status_code=204)
async def deactivate_product(product_id: UUID, service: ProductServiceDep) -> None:
    await service.deactivate(product_id)


@router.post("/{product_id}/stock-adjustments")
async def adjust_stock(
    product_id: UUID, data: StockAdjustment, service: ProductServiceDep
) -> ProductRead:
    return ProductRead.model_validate(
        await service.adjust_stock(product_id, data.delta)
    )
