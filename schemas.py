from pydantic import BaseModel
from uuid import UUID
from datetime import datetime


class User(BaseModel):
    # id: str
    name: str
    email: str
    # created_at: datetime
    # updated_at: datetime


class JWTUser(BaseModel):
    id: UUID
    email: str


class Login(BaseModel):
    email: str


class Pdf(BaseModel):
    id: str
    title: str
    filename: str
    user_id: str
    # created_at: datetime
    # updated_at: datetime


class Vector(BaseModel):
    id: str
    pdf_id: str
    chunk_text: str
    embedding: list[float]
    # created_at: datetime
    # updated_at: datetime


class Query(BaseModel):
    query: str


class PdfQuery(BaseModel):
    query: str


class ChatRequest(BaseModel):
    pdf_ids: list[str]


class ChatResponse(BaseModel):
    id: str
    title: str


class MessageRequest(BaseModel):
    message: str
    role: str
    chat_id: str
    model: str


class MessageResponse(BaseModel):
    id: str
    content: str
    role: str
    chat_id: str
    created_at: datetime
    updated_at: datetime
