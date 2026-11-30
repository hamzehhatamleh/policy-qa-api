from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import main
from chunking import split_into_chunks
from database import Base, get_db
from models import ChunkDB

# ---------- setup: a separate test database ----------
test_engine = create_engine("sqlite:///test_policy.db")
Base.metadata.drop_all(test_engine)     # start clean every run
Base.metadata.create_all(test_engine)   # OK in tests: a throwaway DB, not the real one


def get_test_db():
    with Session(test_engine) as session:
        yield session


main.app.dependency_overrides[get_db] = get_test_db
client = TestClient(main.app)

VACATION = {
    "title": "Vacation Policy",
    "content": (
        "Every full-time employee gets 21 days of paid vacation per year.\n\n"
        "Unused days can be carried over to the next year, up to a maximum of 5 days.\n\n"
        "Vacation requests must be submitted at least two weeks in advance."
    ),
}


def count_chunks(doc_id: int) -> int:
    """Look directly in the test database: how many chunks belong to this document?"""
    with Session(test_engine) as session:
        chunks = session.scalars(select(ChunkDB).where(ChunkDB.document_id == doc_id)).all()
        return len(chunks)


# ---------- 1. the chunking function (no API, no database) ----------
def test_small_paragraphs_are_joined():
    text = "Para one is short.\n\nPara two is also short.\n\nPara three."
    chunks = split_into_chunks(text, max_chars=40)
    assert len(chunks) == 2
    assert chunks[0] == "Para one is short."
    assert chunks[1] == "Para two is also short.\n\nPara three."


def test_empty_pieces_are_skipped():
    text = "A.\n\n\n\n   \n\nB.\n\n"
    chunks = split_into_chunks(text, max_chars=800)
    assert chunks == ["A.\n\nB."]


# ---------- 2. the API ----------
def test_upload_creates_chunks():
    response = client.post("/documents", json=VACATION)
    assert response.status_code == 201
    body = response.json()
    assert "content" not in body            # DocumentSummary hides the content
    assert count_chunks(body["id"]) >= 1    # chunks were saved


def test_delete_removes_chunks():
    doc_id = client.post("/documents", json=VACATION).json()["id"]
    assert count_chunks(doc_id) >= 1        # before: chunks exist

    response = client.delete(f"/documents/{doc_id}")
    assert response.status_code == 204
    assert count_chunks(doc_id) == 0        # after: cascade removed them
    assert client.get(f"/documents/{doc_id}").status_code == 404


def test_delete_missing_document_returns_404():
    response = client.delete("/documents/999999")
    assert response.status_code == 404