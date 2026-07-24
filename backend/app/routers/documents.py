import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi_users import UUIDIDMixin

from app.auth import current_active_user
from app.config import settings
from app.models.schemas import DocumentResponse
from app.services.embeddings import embed_texts
from app.services.pdf import chunk_pdf
from app.services.storage import delete_file, save_file
from app.services.vectorstore import delete_document, upsert_chunks

router = APIRouter(prefix="/documents", tags=["documents"])
logger = structlog.get_logger()

# In-memory document store (swap for a real DB in production)
_documents: dict[str, dict] = {}


async def _process_document(document_id: str, file_content: bytes, filename: str):
    try:
        chunks = chunk_pdf(file_content, document_id, filename)
        if not chunks:
            _documents[document_id]["status"] = "failed"
            return
        texts = [c.text for c in chunks]
        embeddings = await embed_texts(texts)
        upsert_chunks(chunks, embeddings)
        _documents[document_id]["status"] = "indexed"
        logger.info("document_indexed", document_id=document_id, chunks=len(chunks))
    except Exception as e:
        _documents[document_id]["status"] = "failed"
        logger.error("document_processing_failed", document_id=document_id, error=str(e))


@router.post("/upload", response_model=list[DocumentResponse])
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    user=Depends(current_active_user),
):
    if len(files) > settings.max_files_per_upload:
        raise HTTPException(400, f"Max {settings.max_files_per_upload} files per upload")

    results = []
    for file in files:
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise HTTPException(400, f"{file.filename}: only PDF files are accepted")

        content = await file.read()
        if len(content) > settings.max_file_size_mb * 1024 * 1024:
            raise HTTPException(400, f"{file.filename}: exceeds {settings.max_file_size_mb}MB limit")

        document_id, path = save_file(content, file.filename)
        _documents[document_id] = {
            "id": document_id,
            "filename": file.filename,
            "status": "processing",
            "path": path,
            "owner_id": str(user.id),
        }
        background_tasks.add_task(_process_document, document_id, content, file.filename)
        results.append(DocumentResponse(id=document_id, filename=file.filename))

    return results


@router.get("", response_model=list[DocumentResponse])
async def list_documents(user=Depends(current_active_user)):
    return [
        DocumentResponse(**doc)
        for doc in _documents.values()
        if doc.get("owner_id") == str(user.id)
    ]


@router.delete("/{document_id}")
async def delete_doc(document_id: str, user=Depends(current_active_user)):
    doc = _documents.get(document_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    if doc.get("owner_id") != str(user.id):
        raise HTTPException(403, "Not authorized")
    delete_document(document_id)
    delete_file(doc["path"])
    del _documents[document_id]
    return {"status": "deleted"}
