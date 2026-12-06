"""review suspended

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-06 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "review",
        sa.Column("suspended", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(
        "ix_review_user_suspended", "review", ["user_id", "suspended"]
    )


def downgrade() -> None:
    op.drop_index("ix_review_user_suspended", table_name="review")
    op.drop_column("review", "suspended")
