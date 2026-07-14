import json
from typing import AsyncGenerator

import openai

from app.config import settings
from app.services.vectorstore import search

_client: openai.AsyncOpenAI | None = None


def _get_client() -> openai.AsyncOpenAI:
    global _client
    if _client is None:
        _client = openai.AsyncOpenAI(
            api_key=settings.openrouter_api_key,
            base_url="https://openrouter.ai/api/v1",
        )
    return _client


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

    sources = search(query_embedding, document_ids=document_ids)
    messages = _build_messages(query, sources, history)
    client = _get_client()

    stream = await client.chat.completions.create(
        model=settings.openrouter_model,
        messages=messages,
        stream=True,
    )
    async for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content
