import uuid

from sqlalchemy import select

from app.models import Book


async def test_health(client):
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_db_override_shares_session(client, db_session):
    from app.api.deps import get_db

    app = client._transport.app
    override = app.dependency_overrides[get_db]
    gen = override()
    got = await gen.__anext__()
    assert got is db_session
    await gen.aclose()
    db_session.add(Book(id=uuid.uuid4(), slug="t-share", title="T", track="sentence", importer="x", source_file="x"))
    await db_session.flush()
    rows = (await got.execute(select(Book).where(Book.slug == "t-share"))).scalars().all()
    assert len(rows) == 1
