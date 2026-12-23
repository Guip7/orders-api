"""Mede o catálogo em um banco local descartável com as migrations aplicadas."""

import asyncio
from statistics import quantiles
from time import perf_counter

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.main import app

SEED = """
INSERT INTO products (id, sku, name, price, stock_quantity, created_at)
SELECT gen_random_uuid(), 'PERF-' || n, 'Caneca ' || n,
       (n % 20000) / 100.0, n % 10, now() - n * interval '1 second'
FROM generate_series(1, 100000) n
"""
PLAN = """
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM products WHERE is_active IS TRUE
{condition}
ORDER BY created_at DESC, id DESC LIMIT 21
"""


async def prepare() -> None:
    url = make_url(get_settings().database_url)
    if (
        url.database != "orders_benchmark"
        or url.host not in {"127.0.0.1", "localhost", "::1"}
        or url.query
    ):
        raise SystemExit("Use apenas o banco local orders_benchmark.")
    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            if await conn.scalar(text("SELECT EXISTS (SELECT 1 FROM products)")):
                raise SystemExit("A tabela products precisa estar vazia.")
            await conn.execute(text(SEED))
            await conn.execute(text("ANALYZE products"))
            for condition in ("", "AND name ILIKE '%Caneca 9734%'"):
                plan = await conn.scalars(text(PLAN.format(condition=condition)))
                print("\n".join(plan))
    finally:
        await engine.dispose()


def measure(client: TestClient, path: str) -> None:
    durations = []
    for index in range(55):
        start = perf_counter()
        response = client.get(path)
        elapsed = (perf_counter() - start) * 1000
        if response.status_code != 200 or not response.json()["items"]:
            raise RuntimeError(f"Consulta sem resultado válido em {path}")
        if index >= 5:
            durations.append(elapsed)
    p95 = quantiles(durations, n=100, method="inclusive")[94]
    print(f"{path} p95 = {p95:.2f} ms")


if __name__ == "__main__":
    asyncio.run(prepare())
    with TestClient(app) as client:
        for path in (
            "/products",
            "/products?q=Caneca+9734",
            "/products?q=Caneca&in_stock=true&max_price=70",
        ):
            measure(client, path)
