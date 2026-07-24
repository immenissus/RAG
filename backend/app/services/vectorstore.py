import hashlib
import logging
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
from app.exceptions import VectorStoreError
from app.services.pdf import Chunk

_client: QdrantClient | None = None
logger = logging.getLogger(__name__)


def _get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key or None,
        )
    return _client


def ensure_collection():
    try:
        client = _get_client()
        collections = client.get_collections().collections
        names = [c.name for c in collections]
        if settings.qdrant_collection not in names:
            logger.info("creating_qdrant_collection name=%s", settings.qdrant_collection)
            client.create_collection(
                collection_name=settings.qdrant_collection,
                vectors_config=VectorParams(
                    size=settings.embedding_dim,
                    distance=Distance.COSINE,
                ),
            )
    except VectorStoreError:
        raise
    except Exception as e:
        logger.error("ensure_collection_failed collection=%s error=%s", settings.qdrant_collection, str(e), exc_info=True)
        raise VectorStoreError(detail=f"Failed to ensure Qdrant collection: {str(e)}") from e


def _chunk_id(chunk: Chunk) -> str:
    raw = f"{chunk.document_id}:{chunk.page_number}:{chunk.chunk_index}"
    digest = hashlib.sha256(raw.encode()).digest()
    return str(uuid.UUID(bytes=digest[:16]))


def upsert_chunks(chunks: list[Chunk], embeddings: list[list[float]]):
    try:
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
        logger.info("upsert_chunks collection=%s points=%d", settings.qdrant_collection, len(points))
    except VectorStoreError:
        raise
    except Exception as e:
        logger.error("upsert_chunks_failed collection=%s points=%d error=%s", settings.qdrant_collection, len(chunks), str(e), exc_info=True)
        raise VectorStoreError(detail=f"Failed to upsert chunks to Qdrant: {str(e)}") from e


def search(
    query_embedding: list[float],
    top_k: int | None = None,
    document_ids: list[str] | None = None,
) -> list[dict]:
    try:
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
        logger.info("vector_search collection=%s results=%d", settings.qdrant_collection, len(results))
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
    except VectorStoreError:
        raise
    except Exception as e:
        logger.error("vector_search_failed collection=%s error=%s", settings.qdrant_collection, str(e), exc_info=True)
        raise VectorStoreError(detail=f"Failed to search vector store: {str(e)}") from e


def delete_document(document_id: str):
    try:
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
        logger.info("delete_document collection=%s document_id=%s", settings.qdrant_collection, document_id)
    except VectorStoreError:
        raise
    except Exception as e:
        logger.error("delete_document_failed collection=%s document_id=%s error=%s", settings.qdrant_collection, document_id, str(e), exc_info=True)
        raise VectorStoreError(detail=f"Failed to delete document from vector store: {str(e)}") from e
