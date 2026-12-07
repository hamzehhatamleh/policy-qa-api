import os

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from embedder import embed_texts
from answerer import answer_question,MODELS
from database import get_db
from models import DocumentDB,ChunkDB
from retrieval import search
from schemas import AskRequest, AskResponse, DocumentCreate, DocumentDetail, DocumentSummary, RetrievedChunk, SearchHit
from chunking import split_into_chunks


_max = os.getenv("MAX_DISTANCE")
MAX_DISTANCE = float(_max) if _max else None

app = FastAPI()






@app.post("/documents", status_code=status.HTTP_201_CREATED, response_model=DocumentSummary)
def create_document(data: DocumentCreate, session: Session = Depends(get_db)):
    new_doc = DocumentDB(title=data.title, content=data.content)

    chunks = split_into_chunks(data.content)

    try:
        vectors = embed_texts(chunks)
    except RuntimeError:
        vectors = [None] * len(chunks)  

    for pos, chunk in enumerate(chunks):
        new_doc.chunks.append(
            ChunkDB(position=pos, text=chunk, embedding=vectors[pos])
        )

    session.add(new_doc)
    session.commit()
    session.refresh(new_doc)
    return new_doc


@app.get("/documents", response_model=list[DocumentSummary])
def list_documents(session: Session = Depends(get_db)):
    return session.scalars(select(DocumentDB)).all()



@app.get("/documents/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, session: Session = Depends(get_db)):
    doc = session.get(DocumentDB, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with id {document_id} not found",
        )
    return doc



@app.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, session: Session = Depends(get_db)):
    doc = session.get(DocumentDB, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with id {document_id} not found",
        )
    session.delete(doc)
    session.commit()





@app.post("/ask", response_model=AskResponse)
def ask(data: AskRequest, session: Session = Depends(get_db)):
    try:
        q_vec = embed_texts([data.question])[0]
    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="The AI service is busy right now. Please try again later.",
        )

    found = []

    results = search(q_vec, session, top_k=3)        # [(chunk, distance), ...]

    # threshold — the best match is too far → "I don't know" WITHOUT calling Gemini
    if results and MAX_DISTANCE is not None and results[0][1] > MAX_DISTANCE:
        return AskResponse(
            answer="I don't know. I couldn't find this in the company documents.",
            answered=False,
            sources=[],
        )

    found = []
    for chunk, distance in results:
        found.append(chunk)


    if not found:
        return AskResponse(
            answer="I don't know. I couldn't find this in the company documents.",
            answered=False,
            sources=[],
        )

    try:
        result = answer_question(data.question, found)
    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="The AI service is busy right now. Please try again later.",
        )

    sources = []
    for n in result.source_numbers:
        if n < 1 or n > len(found):
            continue
        title = found[n - 1].document.title
        if title not in sources:
            sources.append(title)

    return AskResponse(answer=result.answer, answered=result.answered, sources=sources)








@app.post("/search",response_model=list[SearchHit])
def search_data(data:AskRequest,session: Session = Depends(get_db)):
    found = []

    try:
        emb_que = embed_texts([data.question])[0]

    except RuntimeError:
        raise HTTPException(
                status_code=503,
                detail="The AI service is busy right now. Please try again later.",
            )



    for chunk, distance in search(emb_que, session, top_k=3):
        found.append(SearchHit(title=chunk.document.title, distance=distance))  ## {title: , distance:}

    

    return found









    

    



    
