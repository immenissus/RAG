import logging

from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session
from app.services.vectorstore import _get_client

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health")
async def health_check():
    checks = {}

    # Check PostgreSQL
    try:
        async with async_session() as session:
            await session.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception as e:
        checks["postgres"] = f"error: {str(e)}"
        logger.error("health_check_postgres_failed error=%s", str(e))

    # Check Qdrant
    try:
        client = _get_client()
        client.get_collections()
        checks["qdrant"] = "ok"
    except Exception as e:
        checks["qdrant"] = f"error: {str(e)}"
        logger.error("health_check_qdrant_failed error=%s", str(e))

    healthy = all(v == "ok" for v in checks.values())
    status_code = 200 if healthy else 503

    return {
        "status": "healthy" if healthy else "degraded",
        "checks": checks,
    }
