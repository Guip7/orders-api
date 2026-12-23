from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.schemas.product import CatalogPage, CatalogQuery, ProductRead
from app.services.product import ProductServiceDep

router = APIRouter(prefix="/products", tags=["Catálogo"])


@router.get("")
async def catalog(
    filters: Annotated[CatalogQuery, Query()], service: ProductServiceDep
) -> CatalogPage:
    return await service.catalog(filters)


@router.get("/{product_id}")
async def product(product_id: UUID, service: ProductServiceDep) -> ProductRead:
    return ProductRead.model_validate(await service.get_active(product_id))
