from fastapi import APIRouter

from app.services.vectorstore import _get_client

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    try:
        client = _get_client()
        client.get_collections()
        qdrant_ok = True
    except Exception:
        qdrant_ok = False

    return {
        "status": "healthy" if qdrant_ok else "degraded",
        "qdrant": "ok" if qdrant_ok else "unreachable",
    }
