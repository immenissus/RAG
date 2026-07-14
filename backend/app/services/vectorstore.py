import hashlib
import json
import uuid
from datetime import datetime

from qdrant_client import QdrantClient, models
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.config import settings
from app.services.pdf import Chunk

_client: QdrantClient | None = None


def _get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key or None,
        )
    return _client


def ensure_collection():
    client = _get_client()
    collections = client.get_collections().collections
    names = [c.name for c in collections]
    if settings.qdrant_collection not in names:
        client.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config=VectorParams(
                size=settings.embedding_dim,
                distance=Distance.COSINE,
            ),
        )


def _chunk_id(chunk: Chunk) -> str:
    raw = f"{chunk.document_id}:{chunk.page_number}:{chunk.chunk_index}"
    digest = hashlib.sha256(raw.encode()).digest()
    return str(uuid.UUID(bytes=digest[:16]))


def upsert_chunks(chunks: list[Chunk], embeddings: list[list[float]]):
    client = _get_client()
    ensure_collection()
    points = []
    for chunk, embedding in zip(chunks, embeddings):
        point_id = _chunk_id(chunk)
        payload = {
            "document_id": chunk.document_id,
            "filename": chunk.filename,
            "page_number": chunk.page_number,
            "chunk_index": chunk.chunk_index,
            "text": chunk.text,
            "created_at": datetime.utcnow().isoformat(),
        }
        points.append(PointStruct(id=point_id, vector=embedding, payload=payload))
    client.upsert(collection_name=settings.qdrant_collection, points=points)


def search(
    query_embedding: list[float],
    top_k: int | None = None,
    document_ids: list[str] | None = None,
) -> list[dict]:
    client = _get_client()
    k = top_k or settings.retrieval_top_k
    query_filter = None
    if document_ids:
        query_filter = Filter(
            must=[
                FieldCondition(key="document_id", match=MatchValue(value=did))
                for did in document_ids
            ]
        )
    results = client.search(
        collection_name=settings.qdrant_collection,
        query_vector=query_embedding,
        limit=k,
        query_filter=query_filter,
    )
    return [
        {
            "document_id": hit.payload["document_id"],
            "filename": hit.payload["filename"],
            "page": hit.payload["page_number"],
            "chunk_text": hit.payload["text"],
            "score": hit.score,
        }
        for hit in results
    ]


def delete_document(document_id: str):
    client = _get_client()
    client.delete(
        collection_name=settings.qdrant_collection,
        points_selector=models.FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="document_id", match=MatchValue(value=document_id)
                    )
                ]
            )
        ),
    )
