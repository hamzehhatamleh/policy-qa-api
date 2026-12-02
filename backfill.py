from sqlalchemy import select
from sqlalchemy.orm import Session

from database import engine
from embedder import embed_texts
from models import ChunkDB


def backfill():
    with Session(engine) as session:
        stmt = select(ChunkDB).where(ChunkDB.embedding.is_(None))
        chunks = session.scalars(stmt).all()

        if not chunks:
            print("Embedded 0 chunks")
            return

       
        texts = [chunk.text for chunk in chunks]
        try:
            vectors = embed_texts(texts)
        except RuntimeError as e:
            print(f"Backfill failed: {e}")
            return

        
        for chunk, vector in zip(chunks, vectors):
            chunk.embedding = vector

        session.commit()
        print(f"Embedded {len(chunks)} chunks")


if __name__ == "__main__":
    backfill()