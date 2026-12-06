import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Review(Base):
    """FSRS state per user x card."""

    __tablename__ = "review"

    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True
    )
    card_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("card.id", ondelete="CASCADE"), primary_key=True
    )
    due: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    stability: Mapped[float] = mapped_column(sa.Float, nullable=False, default=0.0)
    difficulty: Mapped[float] = mapped_column(sa.Float, nullable=False, default=0.0)
    reps: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    lapses: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    state: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    # FSRS Card.step; NULL in Review state
    step: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    last_reviewed: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))
    # "Biết rồi": user excludes the card from all future review sessions.
    suspended: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)

    __table_args__ = (
        sa.Index("ix_review_user_due", "user_id", "due"),
        sa.Index("ix_review_user_suspended", "user_id", "suspended"),
    )


class ReviewLog(Base):
    __tablename__ = "review_log"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    card_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("card.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False
    )
    state: Mapped[int | None] = mapped_column(sa.Integer)
    stability: Mapped[float | None] = mapped_column(sa.Float)
    difficulty: Mapped[float | None] = mapped_column(sa.Float)
    duration_ms: Mapped[int | None] = mapped_column(sa.Integer)

    __table_args__ = (sa.Index("ix_review_log_user_reviewed", "user_id", "reviewed_at"),)
