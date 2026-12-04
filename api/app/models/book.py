import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Book(Base):
    __tablename__ = "book"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True)
    slug: Mapped[str] = mapped_column(sa.String, unique=True, nullable=False)
    title: Mapped[str] = mapped_column(sa.String, nullable=False)
    track: Mapped[str] = mapped_column(sa.String, nullable=False)  # collocation|sentence
    grouping_label: Mapped[str | None] = mapped_column(sa.String)
    importer: Mapped[str] = mapped_column(sa.String, nullable=False)
    source_file: Mapped[str] = mapped_column(sa.String, nullable=False)
    order: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)


class Section(Base):
    __tablename__ = "section"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True)
    book_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("book.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    label: Mapped[str] = mapped_column(sa.String, nullable=False)
    title: Mapped[str] = mapped_column(sa.String, nullable=False)
