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
