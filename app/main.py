import os
from langchain_core.messages import HumanMessage

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ChunkDB, DocumentDB
from app.schemas import AskResponse, ChatRequest, ChatResponse, DocumentCreate, DocumentDetail, DocumentSummary
from services.answerer import answer_question
from services.chunking import split_into_chunks
from services.embedder import embed_texts
from fastapi import HTTPException
from app.schemas import AskRequest, SearchHit
from services.retrieval import search

app = FastAPI()

_max = os.getenv("MAX_DISTANCE")
MAX_DISTANCE = float(_max) if _max else None
I_DONT_KNOW = "I don't know. I couldn't find this in the company documents."


@app.get("/health")
def get_health():
    return {"status": "ok"}




@app.post("/documents", response_model=DocumentSummary, status_code=201)
def create_document(data: DocumentCreate, session: Session = Depends(get_db)):
    new_doc = DocumentDB(title=data.title, content=data.content)

    chunks = split_into_chunks(data.content)

    try:                                            
        vectors = embed_texts(chunks)                 # ← one request for all chunks
    except RuntimeError:                              # ← Gemini failed
        vectors = [None] * len(chunks)                # ← Option B: save anyway, backfill later

    for position, chunk in enumerate(chunks):
        new_doc.chunks.append(
            ChunkDB(position=position, text=chunk, embedding=vectors[position])   
        )

    session.add(new_doc)
    session.commit()
    session.refresh(new_doc)

    return new_doc


@app.get("/documents",status_code=200 , response_model=list[DocumentSummary])
def get_documents(session: Session = Depends(get_db)):
    docs=session.scalars(select(DocumentDB)).all()

    return docs 


@app.get("/documents/{doc_id}",status_code=200 , response_model=DocumentDetail)
def get_document(doc_id:int, session: Session = Depends(get_db)):
    doc= session.get(DocumentDB, doc_id)

    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document with id {doc_id} not found")


    return doc




@app.post("/search", response_model=list[SearchHit])
def search_chunks(data: AskRequest, session: Session = Depends(get_db)):
    try:
        question_emb = embed_texts([data.question])[0]      # one question → one vector
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The AI service is busy right now. Please try again later.")

    hits = []
    for chunk, distance in search(question_emb, session):
        hits.append(SearchHit(title=chunk.document.title, distance=distance))
    return hits


@app.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int, session: Session = Depends(get_db)):
    doc = session.get(DocumentDB, doc_id)

    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document with id {doc_id} not found")

    session.delete(doc)    # cascade deletes its chunks too
    session.commit()       # we changed something, so commit







@app.post("/ask", response_model=AskResponse)
def ask(data: AskRequest, session: Session = Depends(get_db)):
    try:
        question_emb = embed_texts([data.question])[0]
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The AI service is busy right now. Please try again later.")

    results = search(question_emb, session)                 # [(chunk, distance), ...]

    if not results:
        return AskResponse(answer=I_DONT_KNOW, answered=False, sources=[])

    closest_distance = results[0][1]                        # the distance of the first tuple
    if MAX_DISTANCE is not None and closest_distance > MAX_DISTANCE:
        return AskResponse(answer=I_DONT_KNOW, answered=False, sources=[])

    found = []
    for chunk, distance in results:                         # keep the chunks only
        found.append(chunk)

    try:
        result = answer_question(data.question, found)
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The AI service is busy right now. Please try again later.")




    sources = []
    for n in result.source_numbers:
        if n < 1 or n > len(found):          # Gemini gave a number we didn't send
            continue
        title = found[n - 1].document.title  # number 1 → found[0]
        if title not in sources:             # no duplicates
            sources.append(title)

    return AskResponse(answer=result.answer, answered=result.answered, sources=sources)



from services.agent import graph


@app.post("/chat" ,response_model=ChatResponse)
def chat(data:ChatRequest):
    m = HumanMessage(data.message)
    config = {"configurable": {"thread_id": data.thread_id}}
    result = graph.invoke({"messages": [m]} , config)


    return ChatResponse(answer=result["messages"][-1].text)
