from sqlalchemy.orm import Session

from app.database import engine
from services.backfill import backfill_embeddings

if __name__ == "__main__":
    with Session(engine) as session:
        filled = backfill_embeddings(session)
    print(f"Filled {filled} chunks")