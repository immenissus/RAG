import logging
from typing import AsyncGenerator

import litellm

from app.config import settings
from app.exceptions import LLMError, VectorStoreError
from app.services.vectorstore import search

logger = logging.getLogger(__name__)


def _build_sources_text(sources: list[dict]) -> str:
    lines = []
    for i, src in enumerate(sources, 1):
        lines.append(
            f"[{i}] (Document: {src['filename']}, Page {src['page']})\n{src['chunk_text']}"
        )
    return "\n\n".join(lines)


def _build_messages(
    query: str, sources: list[dict], history: list[dict]
) -> list[dict]:
    sources_text = _build_sources_text(sources)
    system = f"""You are a helpful assistant that answers questions based on uploaded documents. 
Always cite your sources using [1], [2], etc. markers. 
If the retrieved context does not contain enough information to answer, say so clearly rather than making up information.

Retrieved context:
{sources_text}"""
    messages = [{"role": "system", "content": system}]
    for turn in history:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": query})
    return messages


async def rag_chat(
    query: str,
    history: list[dict],
    document_ids: list[str] | None = None,
    query_embedding: list[float] | None = None,
) -> AsyncGenerator[str, None]:
    if query_embedding is None:
        from app.services.embeddings import embed_query
        query_embedding = await embed_query(query)

    try:
        sources = search(query_embedding, document_ids=document_ids)
    except Exception as e:
        logger.error("rag_chat_search_failed query=%s error=%s", query[:100], str(e), exc_info=True)
        raise VectorStoreError(detail=str(e)) from e

    messages = _build_messages(query, sources, history)

    try:
        logger.info("llm_request model=%s messages=%d", settings.llm_model, len(messages))
        stream = await litellm.acompletion(
            model=settings.llm_model,
            messages=messages,
            api_key=settings.openrouter_api_key,
            api_base="https://openrouter.ai/api/v1",
            stream=True,
        )
        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
        logger.info("llm_request_completed model=%s", settings.llm_model)
    except LLMError:
        raise
    except Exception as e:
        logger.error("llm_request_failed model=%s error=%s", settings.llm_model, str(e), exc_info=True)
        raise LLMError(detail=f"Failed to get response from LLM: {str(e)}") from e
