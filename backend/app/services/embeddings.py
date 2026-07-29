import logging

from openai import AsyncOpenAI

from app.config import settings
from app.exceptions import EmbeddingError

logger = logging.getLogger(__name__)

_gemini_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = AsyncOpenAI(
            api_key="gemini",
            base_url="https://generativelanguage.googleapis.com/v1beta/openai",
            default_headers={"x-goog-api-key": settings.gemini_api_key},
        )
    return _gemini_client


async def embed_texts(texts: list[str]) -> list[list[float]]:
    try:
        logger.info("embedding_request model=%s texts=%d", settings.embedding_model, len(texts))
        client = _get_client()
        response = await client.embeddings.create(
            model=settings.embedding_model,
            input=texts,
        )
        embeddings = [item.embedding for item in response.data]
        logger.info("embedding_completed model=%s vectors=%d", settings.embedding_model, len(embeddings))
        return embeddings
    except EmbeddingError:
        raise
    except Exception as e:
        logger.error("embedding_failed model=%s texts=%d error=%s", settings.embedding_model, len(texts), str(e), exc_info=True)
        raise EmbeddingError(detail=f"Failed to generate embeddings: {str(e)}") from e


async def embed_query(text: str) -> list[float]:
    results = await embed_texts([text])
    return results[0]
