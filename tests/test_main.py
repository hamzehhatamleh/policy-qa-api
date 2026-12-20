from pydantic import config
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from services.backfill import backfill_embeddings
from app.database import Base, get_db
from app.main import app
from app.models import ChunkDB
from app.schemas import ChatResponse
from services.answerer import AnswerOut
from services.chunking import split_into_chunks

test_engine = create_engine("sqlite:///test_policy.db")
Base.metadata.drop_all(test_engine)
Base.metadata.create_all(test_engine)


def get_test_db():
    with Session(test_engine) as session:
        yield session


app.dependency_overrides[get_db] = get_test_db
client = TestClient(app)

DOC = {
    "title": "Vacation Policy",
    "content": "Employees get 21 days of paid vacation per year.\n\nRequests must be sent two weeks before.",
}


def get_chunks(doc_id):
    with Session(test_engine) as session:
        return session.scalars(select(ChunkDB).where(ChunkDB.document_id == doc_id)).all()


def fake_embed_texts(texts):
    return [[0.1] * 768 for _ in texts]


def fake_embed_fails(texts):
    raise RuntimeError("Embedding API down")


def fake_search(question_emb, session, top_k=3):
    chunks = session.scalars(select(ChunkDB).limit(top_k)).all()
    return [(chunk, 0.0) for chunk in chunks]


def fake_search_finds_nothing(question_emb, session, top_k=3):
    return []


def fake_answer(question, chunks):
    return AnswerOut(answer="21 days.", answered=True, source_numbers=[1])


def fake_answer_bad_numbers(question, chunks):
    return AnswerOut(answer="21 days.", answered=True, source_numbers=[1, 1, 0, 99])


@pytest.fixture(autouse=True)
def fake_ai(monkeypatch):
    monkeypatch.setattr("app.main.embed_texts", fake_embed_texts)
    monkeypatch.setattr("app.main.search", fake_search)
    monkeypatch.setattr("app.main.answer_question", fake_answer)


def test_small_paragraphs_are_joined():
    text = "Para one is short.\n\nPara two is also short.\n\nPara three."
    chunks = split_into_chunks(text, max_chars=40)
    assert chunks == ["Para one is short.", "Para two is also short.\n\nPara three."]


def test_empty_text_gives_no_chunks():
    assert split_into_chunks("") == []


def test_health():
    response = client.get("/health")
    assert response.status_code == 200


def test_missing_document_returns_404():
    response = client.get("/documents/999")
    assert response.status_code == 404


def test_upload_document():
    response = client.post("/documents", json=DOC)
    assert response.status_code == 201
    assert "id" in response.json()


def test_upload_saves_embeddings():
    doc_id = client.post("/documents", json=DOC).json()["id"]
    chunks = get_chunks(doc_id)
    assert len(chunks) > 0
    for chunk in chunks:
        assert chunk.embedding is not None


def test_upload_works_when_embedding_fails(monkeypatch):
    monkeypatch.setattr("app.main.embed_texts", fake_embed_fails)
    response = client.post("/documents", json=DOC)
    assert response.status_code == 201
    chunks = get_chunks(response.json()["id"])
    assert len(chunks) > 0
    for chunk in chunks:
        assert chunk.embedding is None


def test_delete_removes_document_and_chunks():
    doc_id = client.post("/documents", json=DOC).json()["id"]
    response = client.delete(f"/documents/{doc_id}")
    assert response.status_code == 204
    assert get_chunks(doc_id) == []
    assert client.get(f"/documents/{doc_id}").status_code == 404


def test_ask_returns_answer_and_sources():
    client.post("/documents", json=DOC)
    response = client.post("/ask", json={"question": "How many vacation days?"})
    assert response.status_code == 200
    data = response.json()
    assert data["answered"] is True
    assert data["sources"] == ["Vacation Policy"]


def test_ask_ignores_bad_source_numbers(monkeypatch):
    monkeypatch.setattr("app.main.answer_question", fake_answer_bad_numbers)
    client.post("/documents", json=DOC)
    response = client.post("/ask", json={"question": "How many vacation days?"})
    assert response.json()["sources"] == ["Vacation Policy"]


def test_ask_nothing_found(monkeypatch):
    monkeypatch.setattr("app.main.search", fake_search_finds_nothing)
    response = client.post("/ask", json={"question": "Can I bring my dog?"})
    data = response.json()
    assert data["answered"] is False
    assert data["sources"] == []


def test_ask_returns_503_when_embedding_fails(monkeypatch):
    monkeypatch.setattr("app.main.embed_texts", fake_embed_fails)
    response = client.post("/ask", json={"question": "How many vacation days?"})
    assert response.status_code == 503



from langchain_core.messages import AIMessage, HumanMessage

class FakeGraph:
    def invoke(self, input, config):
        self.input = input         
        self.config = config        
        return {"messages": [AIMessage("fake answer") ]}     # an AIMessage with "fake answer"


def test_chat_returns_answer(monkeypatch):
    fake = FakeGraph()
    monkeypatch.setattr("app.main.graph", fake)

    response = client.post("/chat", json={ "message":"test" , "thread_id":"11e" })   # the 2 fields of ChatRequest
    assert response.status_code == 200
    assert response.json() == {"answer": "fake answer"}           


def test_chat_passes_thread_id(monkeypatch):
    fake = FakeGraph()
    monkeypatch.setattr("app.main.graph", fake)

    response = client.post("/chat", json={"message": "How many vacation days?", "thread_id": "abc"})

    assert response.status_code == 200
    assert fake.config["configurable"]["thread_id"] == "abc"
    assert fake.input["messages"][-1].text == "How many vacation days?"


def test_chat_missing_thread_id():
    response = client.post("/chat", json={"message": "How many vacation days?"})
    assert response.status_code == 422


def test_backfill_fills_missing_embeddings(monkeypatch):
    monkeypatch.setattr("app.main.embed_texts", fake_embed_fails)
    doc_id = client.post("/documents", json=DOC).json()["id"]

    monkeypatch.setattr("services.backfill.embed_texts", fake_embed_texts)
    with Session(test_engine) as session:
        filled = backfill_embeddings(session)

    assert filled > 0
    for chunk in get_chunks(doc_id):
        assert chunk.embedding is not None


def test_backfill_keeps_none_when_embedding_still_fails(monkeypatch):
    monkeypatch.setattr("app.main.embed_texts", fake_embed_fails)
    doc_id = client.post("/documents", json=DOC).json()["id"]

    monkeypatch.setattr("services.backfill.embed_texts", fake_embed_fails)
    with Session(test_engine) as session:
        assert backfill_embeddings(session) == 0

    for chunk in get_chunks(doc_id):
        assert chunk.embedding is None