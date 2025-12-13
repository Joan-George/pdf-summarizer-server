from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    UploadFile,
    status,
    BackgroundTasks,
    HTTPException,
)
from sqlalchemy.orm import Session
import json
import pypdf
import time
import models
from database import get_db
from routes.auth import get_current_user
from schemas import JWTUser, PdfQuery
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_ollama.llms import OllamaLLM
from typing import List
import logging
from datetime import datetime
import io

logger = logging.getLogger("uvicorn.error")

pdf_router = APIRouter(prefix="/pdf")


def convert_pdf_to_vector(
    file_content: bytes, pdf_id: str, db: Session = Depends(get_db)
) -> str:
    vectorization_started_at = datetime.now()
    vectorization_completed_at = None
    vectorization_status = "in_progress"
    vectorization_error = None
    try:
        pdf_reader = pypdf.PdfReader(io.BytesIO(file_content))
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text()
        # Chunk size optimized for nomic-embed-text (8192 token context)
        # ~512 tokens per chunk = ~2048 characters (1 token ≈ 4 chars)
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=2048,  # ~512 tokens - good for Q&A retrieval
            chunk_overlap=200,  # ~10% overlap to prevent context loss
            length_function=len,  # Character-based splitting
            separators=["\n\n", "\n", ". ", " ", ""],  # Split on paragraphs, sentences
        )
        chunks = text_splitter.split_text(text)
        embeddings = OllamaEmbeddings(model="nomic-embed-text")
        batch_size = 8
        vectors = []

        for i in range(0, len(chunks), batch_size):
            batch_chunks = chunks[i : i + batch_size]
            batch_embeddings = embeddings.embed_documents(batch_chunks)
            for chunk, embedding in zip(batch_chunks, batch_embeddings):
                vectors.append(
                    models.Vectors(
                        pdf_id=str(pdf_id),
                        chunk_text=chunk,
                        embedding=embedding,
                    )
                )
        db.bulk_save_objects(vectors)
        db.commit()
        vectorization_completed_at = datetime.now()
        vectorization_status = "completed"
    except Exception as e:
        db.rollback()
        vectorization_error = str(e)
        vectorization_status = "failed"
        vectorization_completed_at = datetime.now()
    finally:
        logger.info(f"Updating PDF {pdf_id} status to {vectorization_status}")
        logger.info(f"Vectorization started at: {vectorization_started_at}")
        logger.info(f"Vectorization completed at: {vectorization_completed_at}")
        logger.info(f"Vectorization error: {vectorization_error}")
        db.query(models.Pdf).filter(models.Pdf.id == pdf_id).update(
            {
                models.Pdf.vectorization_status: vectorization_status,
                models.Pdf.vectorization_error: vectorization_error,
                models.Pdf.vectorization_started_at: vectorization_started_at,
                models.Pdf.vectorization_completed_at: vectorization_completed_at,
            }
        )
        db.commit()
        return pdf_id


@pdf_router.post("/upload")
async def upload(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: JWTUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload a PDF file. Requires JWT authentication.
    The authenticated user's ID is automatically used as the owner.
    """
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    vector = embeddings.embed_query(f"Extract the title of the PDF: {file.filename}")
    try:
        file_content = file.file.read()
        pdf = models.Pdf(
            title=file.filename,
            filename=file.filename,
            user_id=str(current_user.id),
            vector=vector,
        )
        db.add(pdf)
        db.commit()
        background_tasks.add_task(convert_pdf_to_vector, file_content, str(pdf.id), db)
        return str(pdf.id)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@pdf_router.post(
    "/multiple-upload",
    status_code=status.HTTP_201_CREATED,
    response_model=List[str],
    summary="Upload multiple PDF files",
    description="Upload multiple PDF files. Requires JWT authentication. The authenticated user's ID is automatically used as the owner.",
)
async def multiple_upload(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    current_user: JWTUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload multiple PDF files. Requires JWT authentication.
    The authenticated user's ID is automatically used as the owner.
    """
    logger.info(
        f"Received multiple PDF upload request: {len(files)} files, User: {current_user.email}"
    )
    try:
        pdf_ids = []
        for file in files:
            pdf_id = await upload(background_tasks, file, current_user, db)
            pdf_ids.append(str(pdf_id))
        return pdf_ids
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@pdf_router.post("/search")
async def search(
    query: PdfQuery,
    current_user: JWTUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Search for a PDF. Requires JWT authentication.
    """
    logger.info(f"Received search query: {query.query}, User: {current_user.email}")
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    query_embedding = embeddings.embed_query(query.query)
    try:
        if query.query == "":  # type: ignore
            pdfs = (
                db.query(models.Pdf)
                .filter(
                    models.Pdf.user_id == current_user.id,
                    models.Pdf.vectorization_status == "completed",
                )
                .limit(10)
                .all()
            )
        else:
            pdfs = (
                db.query(models.Pdf)
                .filter(
                    models.Pdf.user_id == current_user.id,
                    models.Pdf.vectorization_status == "completed",
                )
                .order_by(models.Pdf.vector.l2_distance(query_embedding))
                .limit(10)
                .all()
            )
        logger.info(f"Retrieved {len(pdfs)} PDFs for query: {query.query}")
        return [
            {"id": pdf.id, "filename": pdf.filename, "created_at": pdf.created_at}
            for pdf in pdfs
        ]
    except Exception as e:
        logger.error(f"Error searching for PDFs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )
