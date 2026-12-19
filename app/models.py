from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class DocumentDB(Base):
    __tablename__ = "documents"          # the real table name in Postgres

    id: Mapped[int] = mapped_column(primary_key=True)        # Postgres gives 1, 2, 3 ...
    title: Mapped[str] = mapped_column(String(200))          # max 200 characters
    content: Mapped[str] = mapped_column(Text)               # long text, no limit
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),       # POSTGRES fills it when the row is inserted
    )

    # not a column: a Python shortcut, doc.chunks gives the list of its chunks
    chunks: Mapped[list["ChunkDB"]] = relationship(       # quotes: ChunkDB is defined below
        back_populates="document",       # linked to ChunkDB.document
        cascade="all, delete-orphan",    # PYTHON deletes the chunks with session.delete(doc)
    )


class ChunkDB(Base):
    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(              # a real column: which document
        ForeignKey("documents.id", ondelete="CASCADE")     # POSTGRES deletes the chunks too
    )
    position: Mapped[int]                # 0, 1, 2 ... order inside the document
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(768),                     # 768 numbers (pgvector type)
        nullable=True,                   # NULL if Gemini fails at upload (Option B)
    )

    # not a column: chunk.document gives the document object
    document: Mapped["DocumentDB"] = relationship(back_populates="chunks")