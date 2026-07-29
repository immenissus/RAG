import json
import logging
import os
import urllib.parse
import uuid

import boto3
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from config import settings
from models import Base, Document, DocumentStatus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize clients
s3_client = boto3.client("s3")
qdrant_client = QdrantClient(url=settings.qdrant_url)
openai_client = OpenAI(
    api_key="gemini",
    base_url="https://generativelanguage.googleapis.com/v1beta/openai",
    default_headers={"x-goog-api-key": settings.gemini_api_key},
)
engine = create_engine(settings.database_url.replace("+asyncpg", "+psycopg2"))


def ensure_collection():
    collections = [c.name for c in qdrant_client.get_collections().collections]
    if settings.qdrant_collection not in collections:
        qdrant_client.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config=VectorParams(size=settings.embedding_dim, distance=Distance.COSINE),
        )


def download_pdf(bucket: str, key: str) -> bytes:
    response = s3_client.get_object(Bucket=bucket, Key=key)
    return response["Body"].read()


def extract_text_from_pdf(pdf_content: bytes) -> list[tuple[int, str]]:
    from pypdf import PdfReader
    import io

    reader = PdfReader(io.BytesIO(pdf_content))
    pages = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if text.strip():
            pages.append((i + 1, text))
    return pages


def chunk_text(pages: list[tuple[int, str]], document_id: str, filename: str) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = []
    chunk_index = 0
    for page_number, page_text in pages:
        splits = splitter.split_text(page_text)
        for split in splits:
            chunks.append({
                "document_id": document_id,
                "filename": filename,
                "page_number": page_number,
                "chunk_index": chunk_index,
                "text": split,
            })
            chunk_index += 1
    return chunks


def embed_texts(texts: list[str]) -> list[list[float]]:
    response = openai_client.embeddings.create(model=settings.embedding_model, input=texts)
    return [item.embedding for item in response.data]


def upsert_to_qdrant(chunks: list[dict], embeddings: list[list[float]]):
    ensure_collection()
    points = []
    for chunk, embedding in zip(chunks, embeddings):
        raw = f"{chunk['document_id']}:{chunk['page_number']}:{chunk['chunk_index']}"
        digest = __import__("hashlib").sha256(raw.encode()).digest()
        point_id = str(uuid.UUID(bytes=digest[:16]))
        payload = {
            "document_id": chunk["document_id"],
            "filename": chunk["filename"],
            "page_number": chunk["page_number"],
            "chunk_index": chunk["chunk_index"],
            "text": chunk["text"],
        }
        points.append(PointStruct(id=point_id, vector=embedding, payload=payload))
    qdrant_client.upsert(collection_name=settings.qdrant_collection, points=points)


def update_document_status(document_id: str, status: DocumentStatus, page_count: int | None = None):
    with Session(engine) as session:
        doc = session.get(Document, uuid.UUID(document_id))
        if doc:
            doc.status = status
            if page_count is not None:
                doc.page_count = page_count
            session.commit()


def handler(event, context):
    for record in event["Records"]:
        try:
            bucket = record["s3"]["bucket"]["name"]
            key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

            # Extract document_id from key: uploads/{document_id}/{filename}
            parts = key.split("/")
            if len(parts) < 3 or parts[0] != "uploads":
                logger.warning("Unexpected S3 key format: %s", key)
                continue

            document_id = parts[1]
            filename = parts[2]

            logger.info("Processing document %s from bucket %s", document_id, bucket)

            # Update status to processing
            update_document_status(document_id, DocumentStatus.processing)

            # Download and process PDF
            pdf_content = download_pdf(bucket, key)
            pages = extract_text_from_pdf(pdf_content)

            if not pages:
                logger.warning("No text extracted from %s", filename)
                update_document_status(document_id, DocumentStatus.failed)
                continue

            # Chunk and embed
            chunks = chunk_text(pages, document_id, filename)
            texts = [c["text"] for c in chunks]
            embeddings = embed_texts(texts)

            # Upsert to Qdrant
            upsert_to_qdrant(chunks, embeddings)

            # Update status to ready
            page_count = len(set(c["page_number"] for c in chunks))
            update_document_status(document_id, DocumentStatus.ready, page_count=page_count)

            logger.info("Successfully processed %s: %d chunks, %d pages", filename, len(chunks), page_count)

        except Exception as e:
            logger.error("Failed to process record: %s", str(e), exc_info=True)
            if "document_id" in locals():
                update_document_status(document_id, DocumentStatus.failed)
            raise
