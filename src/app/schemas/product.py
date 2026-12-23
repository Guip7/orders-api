import uuid
from datetime import datetime
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProductCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    sku: str = Field(min_length=3, max_length=64, pattern=r"^[A-Z0-9][A-Z0-9-]*$")
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    stock_quantity: int = Field(default=0, ge=0, le=2147483647, strict=True)


class ProductUpdate(BaseModel):
    """Atualização parcial (PATCH). O estoque NÃO muda aqui: tem rota própria."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    is_active: bool | None = None

    @field_validator("name", "price", "is_active", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("field cannot be null")
        return value


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sku: str
    name: str
    description: str | None
    price: Decimal
    stock_quantity: int
    is_active: bool
    created_at: datetime


class StockAdjustment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    delta: int = Field(strict=True, ge=-2147483647, le=2147483647)

    @field_validator("delta")
    @classmethod
    def nonzero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("delta must be nonzero")
        return value


class CatalogQuery(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    q: str | None = Field(
        default=None, min_length=1, max_length=200, pattern=r"^[^\x00]+$"
    )
    min_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    max_price: Decimal | None = Field(
        default=None, ge=0, max_digits=12, decimal_places=2
    )
    in_stock: bool | None = None
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=256)

    @model_validator(mode="after")
    def check_range(self) -> Self:
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price must not exceed max_price")
        return self


class CatalogPage(BaseModel):
    items: list[ProductRead]
    next_cursor: str | None
