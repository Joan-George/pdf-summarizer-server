from email.policy import default
from uuid import UUID
from sqlalchemy import (
    Boolean,
    Column,
    String,
    ForeignKey,
    DateTime,
    UUID as SQLAlchemyUUID,
    Integer,
    Text,
)
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime
from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON
import uuid

Base = declarative_base()
metadata = Base.metadata


class Users(Base):
    __tablename__ = "users"
    id = Column(SQLAlchemyUUID, primary_key=True, index=True, default=uuid.uuid4)
    name = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now)
    chats = relationship("Chats", back_populates="user")
    pdfs = relationship("Pdf", back_populates="user")


class Pdf(Base):
    __tablename__ = "pdfs"
    id = Column(SQLAlchemyUUID, primary_key=True, index=True, default=uuid.uuid4)
    title = Column(String, index=True)
    filename = Column(String)
    user_id = Column(SQLAlchemyUUID, ForeignKey("users.id"))
    vector = Column(Vector(768))
    vectorization_status = Column(String, default="in_progress")
    vectorization_error = Column(String, nullable=True)
    vectorization_started_at = Column(DateTime, nullable=True)
    vectorization_completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.now())
    updated_at = Column(DateTime, default=datetime.now())
    chat_pdf_mapping = relationship("ChatPdfMapping", back_populates="pdf")
    user = relationship("Users", back_populates="pdfs")
    vectors = relationship("Vectors", back_populates="pdf")


class Vectors(Base):
    __tablename__ = "vectors"
    id = Column(SQLAlchemyUUID, primary_key=True, index=True, default=uuid.uuid4)
    pdf_id = Column(SQLAlchemyUUID, ForeignKey("pdfs.id"))
    chunk_text = Column(String)
    embedding = Column(Vector(768))
    pdf = relationship("Pdf", back_populates="vectors")


class Chats(Base):
    __tablename__ = "chats"
    id = Column(SQLAlchemyUUID, primary_key=True, index=True, default=uuid.uuid4)
    user_id = Column(SQLAlchemyUUID, ForeignKey("users.id"))
    title = Column(String, nullable=True)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now())
    updated_at = Column(DateTime, default=datetime.now())
    chat_history = relationship("ChatHistory", back_populates="chat")
    chat_pdf_mapping = relationship("ChatPdfMapping", back_populates="chat")
    user = relationship("Users", back_populates="chats")


class ChatPdfMapping(Base):
    __tablename__ = "chat_pdf_mapping"
    id = Column(SQLAlchemyUUID, primary_key=True, index=True, default=uuid.uuid4)
    chat_id = Column(SQLAlchemyUUID, ForeignKey("chats.id"))
    pdf_id = Column(SQLAlchemyUUID, ForeignKey("pdfs.id"))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now())
    chat = relationship("Chats", back_populates="chat_pdf_mapping")
    pdf = relationship("Pdf", back_populates="chat_pdf_mapping")


class ChatHistory(Base):
    __tablename__ = "chat_history"
    id = Column(SQLAlchemyUUID, primary_key=True, index=True, default=uuid.uuid4)
    chat_id = Column(SQLAlchemyUUID, ForeignKey("chats.id"))
    role = Column(String)
    content = Column(Text, nullable=True)
    sequence_number = Column(Integer, nullable=True)  # Auto-assigned by trigger
    token_count = Column(Integer, nullable=True)
    embedding = Column(Vector(768), nullable=True)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now())
    updated_at = Column(DateTime, default=datetime.now())
    chat = relationship("Chats", back_populates="chat_history")
