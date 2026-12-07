import re

from sqlalchemy import select
from sqlalchemy.orm import Session

STOP_WORDS = {
    "a", "an", "the", "is", "are", "am", "do", "does", "did", "i", "you", "we",
    "my", "your", "of", "to", "in", "on", "at", "for", "and", "or", "can",
    "how", "what", "when", "where", "who", "why", "many", "much", "it", "be",
}


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    filtered_words = [word for word in words if word not in STOP_WORDS]
    return set(filtered_words)


def score(question: str, chunk_text: str) -> int:
    question_words = tokenize(question)
    chunk_words = tokenize(chunk_text)

    common = 0
    for word in question_words:
        if word in chunk_words:
            common += 1
    return common



from sqlalchemy import select
from sqlalchemy.orm import Session

from models import ChunkDB


def search(question_emb: list[float], session: Session, top_k: int = 3) -> list[tuple[ChunkDB, float]]:
    distance = ChunkDB.embedding.cosine_distance(question_emb)
    stmt = (
        select(ChunkDB, distance)
        .where(ChunkDB.embedding.is_not(None))
        .order_by(distance)
        .limit(top_k)  
    )

    return session.execute(stmt).all()






