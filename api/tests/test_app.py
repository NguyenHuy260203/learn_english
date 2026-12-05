import uuid

from sqlalchemy import func, select

from app.models import Book


async def test_health(client):
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_db_override_shares_session(app, client, db_session):
    from fastapi import Depends
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.api.deps import get_db

    @app.post("/api/_test/book")
    async def make_book(db: AsyncSession = Depends(get_db)):
        db.add(Book(id=uuid.uuid4(), slug="t-share", title="T", track="sentence",
                    importer="x", source_file="x"))
        await db.commit()
        return {"ok": True}

    r = await client.post("/api/_test/book")
    assert r.status_code == 200
    # fresh SELECT through the test's session sees the endpoint's committed row
    count = (await db_session.execute(
        select(func.count()).select_from(Book).where(Book.slug == "t-share")
    )).scalar_one()
    assert count == 1


async def test_db_override_rolled_back_between_tests(db_session):
    count = (await db_session.execute(
        select(func.count()).select_from(Book).where(Book.slug == "t-share")
    )).scalar_one()
    assert count == 0
