from collections.abc import Callable
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.schemas.product import ProductCreate, ProductRead, ProductUpdate

VALID = {"sku": "CAM-001", "name": "Camiseta", "price": "49.90"}


def test_create_accepts_valid_data_and_defaults_stock_to_zero() -> None:
    product = ProductCreate.model_validate(VALID)

    assert product.price == Decimal("49.90")
    assert product.stock_quantity == 0
    assert product.description is None


def test_create_strips_whitespace_from_name() -> None:
    product = ProductCreate.model_validate({**VALID, "name": "  Camiseta  "})

    assert product.name == "Camiseta"


@pytest.mark.parametrize(
    "override",
    [
        {"price": "-1"},
        {"price": "10.999"},
        {"price": "1234567890123.00"},
        {"sku": "cam-001"},
        {"sku": "AB"},
        {"name": "   "},
        {"stock_quantity": -1},
    ],
)
def test_create_rejects_invalid_data(override: dict[str, str | int]) -> None:
    with pytest.raises(ValidationError):
        ProductCreate.model_validate({**VALID, **override})


def test_update_is_partial_and_has_no_stock_field() -> None:
    update = ProductUpdate.model_validate({"price": "10.00"})

    assert update.model_dump(exclude_unset=True) == {"price": Decimal("10.00")}
    assert "stock_quantity" not in ProductUpdate.model_fields


def test_price_is_serialized_as_string_in_json() -> None:
    product = ProductRead.model_validate(
        {
            "id": "7d091b38-0000-4000-8000-000000000000",
            "sku": "CAM-001",
            "name": "Camiseta",
            "description": None,
            "price": Decimal("49.90"),
            "stock_quantity": 3,
            "is_active": True,
            "created_at": "2026-01-01T00:00:00Z",
        }
    )

    assert '"price":"49.90"' in product.model_dump_json()


# ---------- regras do banco (Postgres real) ----------

INSERT = (
    "INSERT INTO products (id, sku, name, price, stock_quantity) "
    "VALUES (gen_random_uuid(), :sku, 'Produto', :price, :stock)"
)


def test_database_rejects_negative_stock(db_execute: Callable[..., None]) -> None:
    with pytest.raises(IntegrityError):
        db_execute(INSERT, {"sku": "A-1", "price": 10, "stock": -1})


def test_database_rejects_negative_price(db_execute: Callable[..., None]) -> None:
    with pytest.raises(IntegrityError):
        db_execute(INSERT, {"sku": "A-1", "price": -1, "stock": 0})


def test_database_rejects_duplicate_sku(db_execute: Callable[..., None]) -> None:
    db_execute(INSERT, {"sku": "A-1", "price": 10, "stock": 1})

    with pytest.raises(IntegrityError):
        db_execute(INSERT, {"sku": "A-1", "price": 20, "stock": 2})
