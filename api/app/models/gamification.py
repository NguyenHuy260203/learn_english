import uuid
from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class WeeklyGoal(Base):
    __tablename__ = "weekly_goal"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    week_start: Mapped[date] = mapped_column(sa.Date, nullable=False)  # Monday
    scope_type: Mapped[str] = mapped_column(sa.String, nullable=False)  # book|section|cardset
    scope_ref: Mapped[dict] = mapped_column(JSONB, nullable=False)
    target_new_cards: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    achieved_new_cards: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default="0"
    )
    status: Mapped[str] = mapped_column(sa.String, nullable=False)  # active|completed
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True))

    __table_args__ = (
        sa.UniqueConstraint("user_id", "week_start", name="uq_weekly_goal_user_week"),
    )


class PointEvent(Base):
    __tablename__ = "point_event"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(sa.String, nullable=False)  # new_card|goal_bonus|streak
    points: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    meta: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
    )


class UserStreak(Base):
    __tablename__ = "user_streak"

    user_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True
    )
    current_weeks: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default="0"
    )
    best_weeks: Mapped[int] = mapped_column(
        sa.Integer, nullable=False, default=0, server_default="0"
    )
    last_completed_week: Mapped[date | None] = mapped_column(sa.Date)
