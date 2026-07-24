import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document, DocumentStatus


async def create_document(
    db: AsyncSession,
    owner_id: uuid.UUID,
    filename: str,
    s3_key: str,
) -> Document:
    doc = Document(
        owner_id=owner_id,
        filename=filename,
        s3_key=s3_key,
        status=DocumentStatus.uploading,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc


async def get_document(db: AsyncSession, document_id: uuid.UUID) -> Document | None:
    result = await db.execute(select(Document).where(Document.id == document_id))
    return result.scalar_one_or_none()


async def list_documents_by_owner(db: AsyncSession, owner_id: uuid.UUID) -> list[Document]:
    result = await db.execute(
        select(Document).where(Document.owner_id == owner_id).order_by(Document.created_at.desc())
    )
    return list(result.scalars().all())


async def update_document_status(
    db: AsyncSession,
    document_id: uuid.UUID,
    status: DocumentStatus,
    page_count: int | None = None,
) -> Document | None:
    doc = await get_document(db, document_id)
    if doc is None:
        return None
    doc.status = status
    if page_count is not None:
        doc.page_count = page_count
    await db.commit()
    await db.refresh(doc)
    return doc


async def delete_document(db: AsyncSession, document_id: uuid.UUID) -> bool:
    doc = await get_document(db, document_id)
    if doc is None:
        return False
    await db.delete(doc)
    await db.commit()
    return True
