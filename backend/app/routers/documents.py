import logging
import uuid as uuid_lib

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import current_active_user
from app.config import settings
from app.crud.documents import (
    create_document,
    delete_document,
    get_document,
    list_documents_by_owner,
    update_document_status,
)
from app.database import async_session, get_db
from app.exceptions import (
    AppError,
    DocumentAccessDeniedError,
    DocumentNotFoundError,
    EmbeddingError,
    PDFProcessingError,
    StorageError,
    VectorStoreError,
)
from app.models.document import DocumentStatus
from app.models.schemas import DocumentResponse
from app.services.s3 import generate_presigned_upload_url
from app.services.vectorstore import (
    delete_document as delete_from_vectorstore,
)

router = APIRouter(prefix="/documents", tags=["documents"])
logger = logging.getLogger(__name__)


class PresignResponse(BaseModel):
    document_id: str
    presigned_url: str
    s3_key: str


class CompleteRequest(BaseModel):
    page_count: int | None = None


async def _process_document(document_id: str, s3_key: str, filename: str):
    """Background task: download PDF from S3, parse, embed, upsert to Qdrant."""
    try:
        from app.services.s3 import download_file
        from app.services.pdf import chunk_pdf
        from app.services.embeddings import embed_texts
        from app.services.vectorstore import upsert_chunks

        file_content = download_file(s3_key)
        chunks = chunk_pdf(file_content, document_id, filename)
        if not chunks:
            async with async_session() as db:
                await update_document_status(db, document_id, DocumentStatus.failed)
            logger.warning("document_no_chunks document_id=%s filename=%s", document_id, filename)
            return
        texts = [c.text for c in chunks]
        embeddings = await embed_texts(texts)
        upsert_chunks(chunks, embeddings)
        page_count = len(set(c.page_number for c in chunks))
        async with async_session() as db:
            await update_document_status(db, document_id, DocumentStatus.ready, page_count=page_count)
        logger.info("document_indexed document_id=%s chunks=%d pages=%d", document_id, len(chunks), page_count)
    except (StorageError, PDFProcessingError, EmbeddingError, VectorStoreError) as e:
        logger.error("document_processing_failed document_id=%s error=%s", document_id, str(e), exc_info=True)
        async with async_session() as db:
            await update_document_status(db, document_id, DocumentStatus.failed)
    except Exception as e:
        logger.error("document_processing_unexpected document_id=%s error=%s", document_id, str(e), exc_info=True)
        async with async_session() as db:
            await update_document_status(db, document_id, DocumentStatus.failed)


@router.post("/presign", response_model=PresignResponse)
async def presign_upload(
    request: Request,
    filename: str,
    user=Depends(current_active_user),
    db: AsyncSession = Depends(get_db),
):
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted")

    try:
        s3_key, presigned_url = generate_presigned_upload_url(filename)
    except StorageError as e:
        raise AppError(message="Failed to generate upload URL", status_code=502, detail=e.detail) from e

    doc = await create_document(
        db,
        owner_id=user.id,
        filename=filename,
        s3_key=s3_key,
    )
    return PresignResponse(
        document_id=str(doc.id),
        presigned_url=presigned_url,
        s3_key=s3_key,
    )


@router.post("/{document_id}/complete", response_model=DocumentResponse)
async def complete_upload(
    document_id: str,
    body: CompleteRequest,
    background_tasks: BackgroundTasks,
    user=Depends(current_active_user),
    db: AsyncSession = Depends(get_db),
):
    doc = await get_document(db, uuid_lib.UUID(document_id))
    if not doc:
        raise DocumentNotFoundError()
    if doc.owner_id != user.id:
        raise DocumentAccessDeniedError()
    if doc.status != DocumentStatus.uploading:
        raise AppError(message=f"Document is already {doc.status.value}", status_code=400)

    await update_document_status(db, doc.id, DocumentStatus.processing, page_count=body.page_count)
    background_tasks.add_task(_process_document, str(doc.id), doc.s3_key, doc.filename)

    return DocumentResponse(
        id=str(doc.id),
        filename=doc.filename,
        status=DocumentStatus.processing.value,
        created_at=doc.created_at.isoformat(),
    )


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    user=Depends(current_active_user),
    db: AsyncSession = Depends(get_db),
):
    docs = await list_documents_by_owner(db, user.id)
    return [
        DocumentResponse(id=str(d.id), filename=d.filename, status=d.status.value, created_at=d.created_at.isoformat())
        for d in docs
    ]


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document_status(
    document_id: str,
    user=Depends(current_active_user),
    db: AsyncSession = Depends(get_db),
):
    doc = await get_document(db, uuid_lib.UUID(document_id))
    if not doc:
        raise DocumentNotFoundError()
    if doc.owner_id != user.id:
        raise DocumentAccessDeniedError()
    return DocumentResponse(id=str(doc.id), filename=doc.filename, status=doc.status.value, created_at=doc.created_at.isoformat())


@router.delete("/{document_id}")
async def delete_doc(
    document_id: str,
    user=Depends(current_active_user),
    db: AsyncSession = Depends(get_db),
):
    doc = await get_document(db, uuid_lib.UUID(document_id))
    if not doc:
        raise DocumentNotFoundError()
    if doc.owner_id != user.id:
        raise DocumentAccessDeniedError()
    try:
        delete_from_vectorstore(document_id)
    except VectorStoreError as e:
        logger.warning("delete_vectorstore_failed document_id=%s error=%s", document_id, str(e))
    await delete_document(db, doc.id)
    return {"status": "deleted"}


@router.post("/upload", response_model=list[DocumentResponse])
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    user=Depends(current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Legacy direct upload endpoint (kept for backward compatibility)."""
    if len(files) > settings.max_files_per_upload:
        raise HTTPException(400, f"Max {settings.max_files_per_upload} files per upload")

    results = []
    for file in files:
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise HTTPException(400, f"{file.filename}: only PDF files are accepted")

        content = await file.read()
        if len(content) > settings.max_file_size_mb * 1024 * 1024:
            raise HTTPException(400, f"{file.filename}: exceeds {settings.max_file_size_mb}MB limit")

        from app.services.storage import save_file
        document_id, path = save_file(content, file.filename)
        doc = await create_document(
            db,
            owner_id=user.id,
            filename=file.filename,
            s3_key=path,
        )
        background_tasks.add_task(_process_document, str(doc.id), path, file.filename)
        results.append(DocumentResponse(id=str(doc.id), filename=file.filename, status=doc.status.value))

    return results
