from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

import app.models  # noqa: F401
from app.db import Base


def test_migration_matches_models(migrated_schema):
    """Hand-written Alembic migration must produce exactly the ORM schema."""
    with migrated_schema.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        diff = compare_metadata(ctx, Base.metadata)
    assert diff == [], f"migration/model drift: {diff}"
