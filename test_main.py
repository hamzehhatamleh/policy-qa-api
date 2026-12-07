import pytest                                            # NEW
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import main
from answerer import AnswerOut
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


def upload_vacation():
    return client.post("/documents", json=VACATION).json()["id"]


def count_chunks(doc_id: int) -> int:
    """Look directly in the test database: how many chunks belong to this document?"""
    with Session(test_engine) as session:
        chunks = session.scalars(select(ChunkDB).where(ChunkDB.document_id == doc_id)).all()
        return len(chunks)


def chunks_of(doc_id: int) -> list[ChunkDB]:             # NEW
    with Session(test_engine) as session:
        return session.scalars(select(ChunkDB).where(ChunkDB.document_id == doc_id)).all()


# ---------- NEW: fake the outside services for EVERY test ----------
def fake_embed_texts(texts):
    return [[0.1] * 768 for _ in texts]                  # one fake vector per text, no Gemini


def fake_embed_fails(texts):
    raise RuntimeError("Embedding API down")


def fake_search(question_emb, session, top_k=3):
    chunks = session.scalars(select(ChunkDB).limit(top_k)).all()   # [chunk A, chunk B]
    return [(chunk, 0.0) for chunk in chunks]     


def fake_search_finds_nothing(question_emb, session, top_k=3):
    return []


@pytest.fixture(autouse=True)
def fake_outside_services(monkeypatch):
    monkeypatch.setattr(main, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(main, "search", fake_search)


# ---------- fake models (instead of calling Gemini) ----------
def fake_answer_ok(question, chunks):
    return AnswerOut(answer="You get 21 days.", answered=True, source_numbers=[1])


def fake_answer_never_called(question, chunks):
    raise AssertionError("The model should NOT be called when nothing is found")


def fake_answer_bad_numbers(question, chunks):
    return AnswerOut(answer="Yes.", answered=True, source_numbers=[1, 1, 9])


def fake_answer_busy(question, chunks):
    raise RuntimeError("All models failed")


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


# ---------- 2. the documents API ----------
def test_upload_creates_chunks():
    response = client.post("/documents", json=VACATION)
    assert response.status_code == 201
    body = response.json()
    assert "content" not in body            # DocumentSummary hides the content
    assert count_chunks(body["id"]) >= 1    # chunks were saved


def test_upload_saves_embeddings():                                  # NEW
    doc_id = upload_vacation()
    for chunk in chunks_of(doc_id):
        assert chunk.embedding is not None
        assert len(chunk.embedding) == 768


def test_upload_still_works_when_embedding_fails(monkeypatch):      # NEW (option B)
    monkeypatch.setattr(main, "embed_texts", fake_embed_fails)

    response = client.post("/documents", json=VACATION)
    assert response.status_code == 201
    for chunk in chunks_of(response.json()["id"]):
        assert chunk.embedding is None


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


# ---------- 3. /ask with a fake model ----------
def test_ask_returns_answer_with_source(monkeypatch):
    upload_vacation()
    monkeypatch.setattr(main, "answer_question", fake_answer_ok)

    response = client.post("/ask", json={"question": "How many vacation days do I get?"})
    assert response.status_code == 200
    assert response.json() == {
        "answer": "You get 21 days.",
        "answered": True,
        "sources": ["Vacation Policy"],
    }


def test_ask_nothing_found_does_not_call_the_model(monkeypatch):
    monkeypatch.setattr(main, "search", fake_search_finds_nothing)   # NEW
    monkeypatch.setattr(main, "answer_question", fake_answer_never_called)

    response = client.post("/ask", json={"question": "Quantum zebra xylophone?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answered"] is False
    assert body["sources"] == []


def test_ask_ignores_invalid_and_duplicate_numbers(monkeypatch):
    upload_vacation()
    monkeypatch.setattr(main, "answer_question", fake_answer_bad_numbers)

    response = client.post("/ask", json={"question": "Can I carry over unused vacation days?"})
    assert response.status_code == 200
    assert response.json()["sources"] == ["Vacation Policy"]     # once, and 9 ignored


def test_ask_returns_503_when_model_is_busy(monkeypatch):
    upload_vacation()
    monkeypatch.setattr(main, "answer_question", fake_answer_busy)

    response = client.post("/ask", json={"question": "How many vacation days do I get?"})
    assert response.status_code == 503


def test_ask_returns_503_when_embedding_fails(monkeypatch):         # NEW
    monkeypatch.setattr(main, "embed_texts", fake_embed_fails)
    monkeypatch.setattr(main, "answer_question", fake_answer_never_called)

    response = client.post("/ask", json={"question": "How many vacation days do I get?"})
    assert response.status_code == 503 