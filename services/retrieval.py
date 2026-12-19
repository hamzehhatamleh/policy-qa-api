from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChunkDB



## get top k chunks similar to the user's question
def search(question_emb: list[float], session: Session, top_k: int = 3) -> list[tuple[ChunkDB, float]]:
    distance = ChunkDB.embedding.cosine_distance(question_emb)   # SQL: embedding <=> '[...]'

    stmt = (
        select(ChunkDB, distance)                    # 2 columns: the chunk + its distance
        .where(ChunkDB.embedding.is_not(None))       # skip chunks with no vector
        .order_by(distance)                          # closest first
        .limit(top_k)                                # only the top 3
    )
    return session.execute(stmt).all()               # [(chunk, distance), ...]