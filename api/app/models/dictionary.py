import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Dictionary(Base):
    __tablename__ = "dictionary"

    word: Mapped[str] = mapped_column(sa.String, primary_key=True)
    pos: Mapped[str | None] = mapped_column(sa.String)
    ipa_uk: Mapped[str | None] = mapped_column(sa.String)
    ipa_us: Mapped[str | None] = mapped_column(sa.String)
    audio_uk: Mapped[str | None] = mapped_column(sa.String)
    audio_us: Mapped[str | None] = mapped_column(sa.String)
    definitions: Mapped[list | dict | None] = mapped_column(JSONB)
    url: Mapped[str | None] = mapped_column(sa.String)
