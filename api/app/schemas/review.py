from typing import Literal
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class QueueCard(BaseModel):
    card_id: UUID
    item_id: UUID
    track: str
    template: str
    kind: str
    term: str
    is_new: bool
    due: datetime | None
    payload: dict


class QueueOut(BaseModel):
    cards: list[QueueCard]
    due_count: int
    new_remaining: int


class GradeIn(BaseModel):
    card_id: UUID
    rating: Literal[1, 2, 3, 4]
    duration_ms: int | None = None


class GradeOut(BaseModel):
    card_id: UUID
    due: datetime
    state: int
    reps: int
    lapses: int
    is_new_introduced: bool


class CountsOut(BaseModel):
    due_now: int
    new_remaining_today: int
    learning: int
    reviews_today: int
    daily_target: int
    daily_met: bool
    streak_days: int


class SuspendIn(BaseModel):
    card_id: UUID


class SuspendedCardOut(BaseModel):
    card_id: UUID
    term: str
    template: str
    book_slug: str
    book_title: str
    section_label: str
    suspended_at: datetime | None


class SuspendedListOut(BaseModel):
    items: list[SuspendedCardOut]
    total: int
    limit: int
    offset: int
