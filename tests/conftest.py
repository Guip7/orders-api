import asyncio
import os
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

# Precisam rodar antes de qualquer import de `app.main` (que lê as Settings).
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/test"
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-with-at-least-32-characters")

from app.core import security  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.db import Base, get_session  # noqa: E402
from app.main import app  # noqa: E402

TRUNCATE_ALL = "TRUNCATE TABLE refresh_tokens, users, products RESTART IDENTITY CASCADE"

DEFAULT_TEST_DATABASE_URL = (
    "postgresql+asyncpg://orders:orders_dev_password@localhost:5432/orders_test"
)


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _fast_password_hasher(monkeypatch: pytest.MonkeyPatch) -> None:
    """Só nos testes: parâmetros mínimos do argon2 para a suíte não ficar lenta."""
    monkeypatch.setattr(
        security,
        "_password_hasher",
        PasswordHasher(time_cost=1, memory_cost=8, parallelism=1),
    )


@pytest.fixture(scope="session")
def test_database_url() -> Iterator[str]:
    """Banco de teste real (Postgres). Recria o schema uma vez por sessão."""
    url = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)

    async def setup() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
                await conn.run_sync(Base.metadata.create_all)
        finally:
            await engine.dispose()

    try:
        asyncio.run(setup())
    except Exception as exc:
        if os.environ.get("CI"):
            raise
        pytest.skip(
            f"Postgres de teste indisponível ({exc.__class__.__name__}). "
            "Suba o banco e crie o database `orders_test`."
        )
    yield url


@pytest.fixture
def client(test_database_url: str) -> Iterator[TestClient]:
    # NullPool: cada operação abre a própria conexão, sem prender o pool a um loop.
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    maker = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        async with maker() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

    async def cleanup() -> None:
        async with engine.begin() as conn:
            await conn.execute(text(TRUNCATE_ALL))
        await engine.dispose()

    asyncio.run(cleanup())


@pytest.fixture
def db_execute(test_database_url: str) -> Iterator[Callable[..., None]]:
    """Roda um SQL direto no banco de teste (para preparar cenários)."""

    def run(statement: str, params: dict[str, Any] | None = None) -> None:
        async def _run() -> None:
            engine = create_async_engine(test_database_url, poolclass=NullPool)
            try:
                async with engine.begin() as conn:
                    await conn.execute(text(statement), params or {})
            finally:
                await engine.dispose()

        asyncio.run(_run())

    yield run
    run(TRUNCATE_ALL)


@pytest.fixture
async def session_maker(
    test_database_url: str,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        async with engine.begin() as conn:
            await conn.execute(text(TRUNCATE_ALL))
        await engine.dispose()


@pytest.fixture
def customer_headers(client: TestClient) -> dict[str, str]:
    email = "catalog@example.com"
    password = "catalog-test-password"
    client.post("/auth/register", json={"email": email, "password": password})
    login = client.post("/auth/login", data={"username": email, "password": password})
    return {"Authorization": "Bearer " + login.json()["access_token"]}


@pytest.fixture
def admin_headers(
    customer_headers: dict[str, str], db_execute: Callable[..., None]
) -> dict[str, str]:
    db_execute("UPDATE users SET role='admin' WHERE email='catalog@example.com'")
    return customer_headers
