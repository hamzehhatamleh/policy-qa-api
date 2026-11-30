from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import DocumentDB,ChunkDB
from retrieval import search
from schemas import AskRequest, DocumentCreate, DocumentDetail, DocumentSummary, RetrievedChunk
from chunking import split_into_chunks
app = FastAPI()


@app.post("/documents", status_code=status.HTTP_201_CREATED, response_model=DocumentSummary)
def create_document(data: DocumentCreate, session: Session = Depends(get_db)):
    new_doc = DocumentDB(title=data.title, content=data.content)

    chunks = split_into_chunks(data.content)

    for pos,chunk in enumerate(chunks):
        new_doc.chunks.append(ChunkDB(position = pos , text = chunk))
       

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




@app.post("/ask", response_model=list[RetrievedChunk])
def ask(data: AskRequest, session: Session = Depends(get_db)):
    chunks = session.scalars(select(ChunkDB)).all()         
    found = search(data.question, chunks, top_k=3)           

    results = []                                              
    for chunk in found:
        results.append({
            "document_id": chunk.document_id,
            "document_title": chunk.document.title,          
            "position": chunk.position,
            "text": chunk.text,
        })
    return results

