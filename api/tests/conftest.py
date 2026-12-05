import pytest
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
        await conn.run_sync(Base.metadata.drop_all)  # clean baseline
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


@pytest.fixture
def migrated_schema():
    """Fresh schema built by `alembic upgrade head` on the TEST DB.

    Yields a sync engine. On teardown the ORM (create_all) schema is restored so
    later tests do not depend on test order.
    """
    from pathlib import Path

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text

    sync_url = make_url(settings.TEST_DATABASE_URL).set(drivername="postgresql+psycopg")
    db_name = sync_url.database or ""
    assert db_name.endswith("_test"), "refusing to wipe a non-test database"
    url_str = sync_url.render_as_string(hide_password=False)
    eng = create_engine(url_str)

    def _reset():
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))

    original = settings.SYNC_DATABASE_URL
    settings.SYNC_DATABASE_URL = url_str  # alembic env.py reads this
    try:
        _reset()
        cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        command.upgrade(cfg, "head")
        yield eng
    finally:
        settings.SYNC_DATABASE_URL = original
        _reset()
        Base.metadata.create_all(eng)
        eng.dispose()


@pytest_asyncio.fixture
async def app(db_session):
    """Fresh app whose get_db yields the shared, rolled-back db_session."""
    from app.api.deps import get_db
    from app.main import create_app

    application = create_app()

    async def _override():
        yield db_session

    application.dependency_overrides[get_db] = _override
    yield application
    application.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(app):
    import httpx

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


@pytest.fixture(autouse=True)
def _reset_auth_ratelimit():
    """Keep the in-process auth limiter from leaking counts across tests."""
    from app.api import ratelimit

    ratelimit.reset()
    yield
    ratelimit.reset()
