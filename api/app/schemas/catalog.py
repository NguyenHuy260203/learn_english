from uuid import UUID

from pydantic import BaseModel


class SectionNode(BaseModel):
    id: UUID
    order: int
    label: str
    title: str
    due_count: int
    new_count: int


class BookNode(BaseModel):
    id: UUID
    slug: str
    title: str
    track: str
    grouping_label: str | None
    order: int
    due_count: int
    new_count: int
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
