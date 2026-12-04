from sqlalchemy import select


async def test_db_session_executes_select_1(db_session):
    assert await db_session.scalar(select(1)) == 1
