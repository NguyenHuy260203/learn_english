import uuid

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Item(Base):
    __tablename__ = "item"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True)
    book_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("book.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("section.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    kind: Mapped[str] = mapped_column(sa.String, nullable=False)
    term: Mapped[str] = mapped_column(sa.String, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)


class Card(Base):
    __tablename__ = "card"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True)
    item_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("item.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template: Mapped[str] = mapped_column(sa.String, nullable=False)
    order: Mapped[int] = mapped_column(sa.Integer, nullable=False)
