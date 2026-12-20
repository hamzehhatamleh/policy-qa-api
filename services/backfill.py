from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChunkDB
from services.embedder import embed_texts


def backfill_embeddings(session: Session) -> int:
    """Embed every chunk that has no embedding yet. Returns how many were filled."""
    chunks = session.scalars(select(ChunkDB).where(ChunkDB.embedding.is_(None))).all()
    if not chunks:
        return 0

    try:
        vectors = embed_texts([chunk.text for chunk in chunks])
    except Exception:
        return 0      # still down: leave them as None and try again next time

    for chunk, vector in zip(chunks, vectors):
        chunk.embedding = vector
    session.commit()
    return len(chunks)