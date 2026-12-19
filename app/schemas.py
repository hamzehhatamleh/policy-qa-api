
from datetime import datetime



from pydantic import BaseModel, ConfigDict, Field


class DocumentCreate(BaseModel):
    title:str = Field(min_length=3,max_length=200)
    content:str = Field(min_length=1)



class ChatRequest(BaseModel):
    message:str = Field(min_length=3 , max_length=500)
    thread_id: str


class ChatResponse(BaseModel):
    answer:str




class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id:int
    title:str
    created_at:datetime



class DocumentDetail(DocumentSummary):
    content:str



class AskResponse(BaseModel):
    answer: str
    answered: bool
    sources: list[str]


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class SearchHit(BaseModel):
    title: str
    distance: float