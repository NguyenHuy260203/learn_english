from uuid import UUID

from pydantic import BaseModel


class SectionNode(BaseModel):
    id: UUID
    order: int
    label: str
    title: str
    due_count: int
    new_count: int
    # Progress: total = cards not suspended for this user; done = cards with a
    # Review row (suspended or not). completed = done_cards == total_cards.
    total_cards: int
    done_cards: int


class BookNode(BaseModel):
    id: UUID
    slug: str
    title: str
    track: str
    grouping_label: str | None
    order: int
    due_count: int
    new_count: int
    total_cards: int
    done_cards: int
    sections: list[SectionNode]


class TrackNode(BaseModel):
    track: str
    books: list[BookNode]


class CatalogOut(BaseModel):
    tracks: list[TrackNode]


class SectionCardNode(BaseModel):
    card_id: UUID
    template: str
    order: int
    is_new: bool


class SectionItemNode(BaseModel):
    item_id: UUID
    order: int
    kind: str
    term: str
    cards: list[SectionCardNode]


class SectionItemsOut(BaseModel):
    section_id: UUID
    items: list[SectionItemNode]
