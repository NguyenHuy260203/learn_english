from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class GoalIn(BaseModel):
    scope_type: Literal["book", "section", "cardset"]
    scope_ref: dict
    target_new_cards: int = Field(ge=1)


class GoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    week_start: date
    scope_type: str
    scope_ref: dict
    target_new_cards: int
    achieved_new_cards: int
    status: str
    completed_at: datetime | None


class StreakOut(BaseModel):
    current_weeks: int
    best_weeks: int
    active: bool


class CurrentStateOut(BaseModel):
    week_start: date
    goal: GoalOut | None
    reminder: bool
    suggested_target: int
    points_total: int
    streak: StreakOut
