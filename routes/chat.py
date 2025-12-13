import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
import logging
import models
from schemas import MessageRequest, MessageResponse, PdfQuery, ChatRequest, ChatResponse
from database import get_db
from routes.auth import get_current_user
from langchain_ollama import OllamaEmbeddings
from langchain_ollama.llms import OllamaLLM

chat_router = APIRouter(prefix="/chat")
logger = logging.getLogger("uvicorn.error")


@chat_router.post("/pdf/{id}")
async def pdf_chat(
    id: str,
    query: PdfQuery,
    current_user: models.Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Chat with a PDF. Requires JWT authentication.
    Users can only chat with their own PDFs.
    """
    logger.info(
        f"Received PDF chat query: {query.query}, PDF ID: {id}, User: {current_user.email}"
    )

    # Verify the PDF belongs to the current user
    pdf = (
        db.query(models.Pdf)
        .filter(models.Pdf.id == id, models.Pdf.user_id == current_user.id)
        .first()
    )
    if not pdf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF not found or you don't have access to it",
        )

    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    query_embedding = embeddings.embed_query(query.query)
    chunks = (
        db.query(models.Vectors)
        .filter(models.Vectors.pdf_id.in_([id]))
        .order_by(models.Vectors.embedding.l2_distance(query_embedding))
        .limit(10)
        .all()
    )
    logger.info(f"Retrieved {len(chunks)} chunks for PDF ID: {id}")
    formatted_chunks = [str(chunk.chunk_text) for chunk in chunks]
    context = "\n".join(formatted_chunks)
    logger.info(f"Prompt context length (chars): {len(context)}")
    prompt = f"""Context:
    {context}

    Answer the following question based only on the context above and respond in Markdown format for high readability and structure:
    {query.query}

    If the answer requires lists, tables, or code, format them as Markdown."""
    logger.info(f"Prompt to LLM (first 500 chars): {prompt[:500]}")
    llm = OllamaLLM(model="gemma3:1b", temperature=0.0)

    def response_stream():
        for chunk in llm.stream(prompt):
            yield chunk

    logger.info("Returning streaming response from LLM")
    return StreamingResponse(response_stream(), media_type="text/plain")


@chat_router.get("/all-chats")
async def all_chats(
    current_user: models.Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get all chats for the current user.
    """
    chats = db.query(models.Chats).filter(models.Chats.user_id == current_user.id).all()
    logger.info(f"Found {len(chats)} chats for user {current_user.email}: {chats}")
    return [
        {
            "id": str(chat.id),
            "created_at": chat.created_at,
            "title": chat.title,
        }
        for chat in chats
    ]


@chat_router.post("/create-chat", response_model=ChatResponse)
async def create_chat(
    chat_request: ChatRequest,
    current_user: models.Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Create a new chat.
    """
    chat = models.Chats(user_id=current_user.id, title=str("New chat"))
    db.add(chat)
    db.commit()
    db.refresh(chat)
    for pdf_id in chat_request.pdf_ids:
        chat_pdf_mapping = models.ChatPdfMapping(chat_id=str(chat.id), pdf_id=pdf_id)
        db.add(chat_pdf_mapping)
    db.commit()
    return ChatResponse(id=str(chat.id), title=str(chat.title))


@chat_router.get("/{id}")
async def get_chat(
    id: str,
    current_user: models.Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get a chat by ID.
    """
    chat = (
        db.query(models.Chats)
        .options(
            joinedload(models.Chats.chat_pdf_mapping).joinedload(
                models.ChatPdfMapping.pdf
            )
        )
        .filter(models.Chats.id == id, models.Chats.user_id == current_user.id)
        .first()
    )
    if not chat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found"
        )
    return {
        "id": str(chat.id),
        "title": chat.title,
        "created_at": chat.created_at,
        "updated_at": chat.updated_at,
        "pdfs": [
            {
                "id": str(mapping.pdf.id),
                "title": mapping.pdf.title,
                "filename": mapping.pdf.filename,
            }
            for mapping in chat.chat_pdf_mapping
            if mapping.pdf is not None
        ],
    }


@chat_router.post("/{id}/messages", response_model=list[MessageResponse])
async def create_message(
    id: str,
    message_request: MessageRequest,
    current_user: models.Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Create a new message.
    """
    message = (
        db.query(models.ChatHistory)
        .filter(models.ChatHistory.chat_id == id)
        .order_by(models.ChatHistory.created_at.desc())
        .limit(20)  # get last 20 messages
        .all()
    )
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Message not found"
        )
    messages = [
        MessageResponse(
            id=str(message.id),
            content=str(message.content),
            role=str(message.role),
            chat_id=id,
            created_at=datetime.datetime.fromtimestamp(message.created_at.timestamp()),
            updated_at=(
                datetime.datetime.fromtimestamp(message.updated_at.timestamp())
                if message.updated_at is not None
                else datetime.datetime.now()
            ),
        )
        for message in message
        if message.is_deleted is False
    ]
    return messages


@chat_router.post("/{id}/message")
async def stream_message(
    id: str,
    message: str,
    role: str,
    current_user: models.Users = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Stream messages for a chat.
    """
    logger.info(
        f"Streaming message: {message}, Role: {role}, Chat ID: {id}, User: {current_user.email}"
    )
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    query_embedding = embeddings.embed_query(message)
    logger.info(f"Query embedding: {query_embedding}")
    chat_history = models.ChatHistory(chat_id=id, role=role, content=message)
    db.add(chat_history)
    db.flush()
    db.refresh(chat_history)
    logger.info(f"Chat history: {chat_history}")
    chunks = (
        db.query(models.Vectors)
        .join(
            models.ChatPdfMapping, models.Vectors.pdf_id == models.ChatPdfMapping.pdf_id
        )
        .filter(
            models.ChatPdfMapping.chat_id == id,
            models.Vectors.embedding.l2_distance(query_embedding) < 0.5,
        )
        .all()
    )
    logger.info(f"Chunks: {chunks}")
    context = "\n".join([str(chunk.chunk_text) for chunk in chunks])
    logger.info(f"Context: {context}")
    prompt = f"""Context:
    {context}

    Answer the following question based only on the context above and respond in Markdown format for high readability and structure:
    {message}

    If the answer requires lists, tables, or code, format them as Markdown."""
    llm = OllamaLLM(model="gemma3:1b", temperature=0.0)
    logger.info(f"Prompt: {prompt}")
    response = llm.invoke(input=prompt)
    logger.info(f"Response: {response}")
    chat_history.content = str(response)
    db.commit()
    db.refresh(chat_history)
    return MessageResponse(
        id=str(chat_history.id),
        content=str(response),
        role=str(chat_history.role),
        chat_id=id,
        created_at=datetime.datetime.fromtimestamp(chat_history.created_at.timestamp()),
        updated_at=datetime.datetime.fromtimestamp(chat_history.updated_at.timestamp()),
    )
