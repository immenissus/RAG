import logging

import litellm

from app.config import settings
from app.exceptions import EmbeddingError

litellm.api_key = settings.openai_api_key
logger = logging.getLogger(__name__)


async def embed_texts(texts: list[str]) -> list[list[float]]:
    try:
        logger.info("embedding_request model=%s texts=%d", settings.embedding_model, len(texts))
        response = await litellm.aembeddings(
            model=settings.embedding_model,
            input=texts,
        )
        embeddings = [item["embedding"] for item in response.data]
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
