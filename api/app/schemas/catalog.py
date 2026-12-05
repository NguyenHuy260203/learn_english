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
