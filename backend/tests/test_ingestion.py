import uuid
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.documents import create_document, get_document, update_document_status
from app.models.document import DocumentStatus


@pytest.mark.asyncio
async def test_document_status_transitions(db_session: AsyncSession):
    owner_id = uuid.uuid4()
    doc = await create_document(
        db_session,
        owner_id=owner_id,
        filename="test.pdf",
        s3_key="uploads/test/test.pdf",
    )

    assert doc.status == DocumentStatus.uploading

    # Transition to processing
    doc = await update_document_status(db_session, doc.id, DocumentStatus.processing)
    assert doc.status == DocumentStatus.processing

    # Transition to ready
    doc = await update_document_status(db_session, doc.id, DocumentStatus.ready, page_count=5)
    assert doc.status == DocumentStatus.ready
    assert doc.page_count == 5


@pytest.mark.asyncio
async def test_document_failure_status(db_session: AsyncSession):
    owner_id = uuid.uuid4()
    doc = await create_document(
        db_session,
        owner_id=owner_id,
        filename="bad.pdf",
        s3_key="uploads/bad/bad.pdf",
    )

    # Transition to processing then failed
    await update_document_status(db_session, doc.id, DocumentStatus.processing)
    doc = await update_document_status(db_session, doc.id, DocumentStatus.failed)

    assert doc.status == DocumentStatus.failed


@pytest.mark.asyncio
async def test_document_owner_scoping(db_session: AsyncSession):
    owner1 = uuid.uuid4()
    owner2 = uuid.uuid4()

    doc1 = await create_document(
        db_session,
        owner_id=owner1,
        filename="owner1.pdf",
        s3_key="uploads/owner1/owner1.pdf",
    )

    doc2 = await create_document(
        db_session,
        owner_id=owner2,
        filename="owner2.pdf",
        s3_key="uploads/owner2/owner2.pdf",
    )

    # Verify documents exist
    fetched1 = await get_document(db_session, doc1.id)
    fetched2 = await get_document(db_session, doc2.id)

    assert fetched1 is not None
    assert fetched2 is not None
    assert fetched1.owner_id == owner1
    assert fetched2.owner_id == owner2


@pytest.mark.asyncio
async def test_idempotent_status_update(db_session: AsyncSession):
    owner_id = uuid.uuid4()
    doc = await create_document(
        db_session,
        owner_id=owner_id,
        filename="idem.pdf",
        s3_key="uploads/idem/idem.pdf",
    )

    # Update status twice to same value
    await update_document_status(db_session, doc.id, DocumentStatus.processing)
    doc = await update_document_status(db_session, doc.id, DocumentStatus.ready)
    doc = await update_document_status(db_session, doc.id, DocumentStatus.ready)

    assert doc.status == DocumentStatus.ready
