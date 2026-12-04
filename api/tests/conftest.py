import pytest_asyncio
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import settings
import app.models  # noqa: F401  (registers all models on Base.metadata)
from app.db import Base


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    db_name = make_url(settings.TEST_DATABASE_URL).database or ""
    if not db_name.endswith("_test"):
        raise RuntimeError(
            f"Refusing to create schema: TEST_DATABASE_URL database {db_name!r} "
            "must end with '_test'"
        )
    engine = create_async_engine(settings.TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine):
    """AsyncSession inside an outer transaction that is always rolled back."""
    async with test_engine.connect() as conn:
        trans = await conn.begin()
        session = AsyncSession(
            bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()
