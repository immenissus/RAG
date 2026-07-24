import json
import logging
import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.auth import current_active_user
from app.exceptions import AppError, LLMError, VectorStoreError
from app.models.schemas import (
    ChatHistoryEntry,
    ChatHistoryResponse,
    ChatRequest,
    SourceChunk,
)
from app.services.embeddings import embed_query
from app.services.llm import rag_chat
from app.services.vectorstore import search

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)

_conversations: dict[str, list[dict]] = {}


@router.post("/chat")
async def chat(request: Request, body: ChatRequest, user=Depends(current_active_user)):
    conversation_id = body.conversation_id or str(uuid.uuid4())

    if conversation_id not in _conversations:
        _conversations[conversation_id] = []

    history = _conversations[conversation_id]

    try:
        query_embedding = await embed_query(body.query)
    except AppError:
        raise
    except Exception as e:
        logger.error("chat_embed_failed query=%s error=%s", body.query[:100], str(e), exc_info=True)
        raise AppError(message="Failed to process your query", status_code=500, detail=str(e)) from e

    try:
        sources = search(
            query_embedding,
            document_ids=body.document_ids,
        )
    except AppError:
        raise
    except Exception as e:
        logger.error("chat_search_failed query=%s error=%s", body.query[:100], str(e), exc_info=True)
        raise AppError(message="Failed to search documents", status_code=500, detail=str(e)) from e

    if not sources:
        return {
            "answer": "I don't have any relevant documents to answer your question. Please upload some PDFs first.",
            "sources": [],
            "conversation_id": conversation_id,
        }

    async def stream_with_tracking():
        full_answer = ""
        try:
            async for token in rag_chat(
                body.query,
                history,
                body.document_ids,
                query_embedding,
            ):
                full_answer += token
                yield token
            _conversations[conversation_id].append({"role": "user", "content": body.query})
            _conversations[conversation_id].append({"role": "assistant", "content": full_answer})
        except LLMError as e:
            error_msg = f"\n\n[Error: {e.message}]"
            yield error_msg
            logger.error("chat_stream_llm_error conversation=%s error=%s", conversation_id, str(e))
        except Exception as e:
            error_msg = f"\n\n[Error: An unexpected error occurred during response generation]"
            yield error_msg
            logger.error("chat_stream_error conversation=%s error=%s", conversation_id, str(e), exc_info=True)

    return StreamingResponse(
        stream_with_tracking(),
        media_type="text/plain",
        headers={"X-Conversation-Id": conversation_id, "X-Sources": _sources_header(sources)},
    )


def _sources_header(sources: list[dict]) -> str:
    return json.dumps(sources)


@router.get("/chat/{conversation_id}/history", response_model=ChatHistoryResponse)
async def chat_history(conversation_id: str, user=Depends(current_active_user)):
    history = _conversations.get(conversation_id, [])
    entries = [
        ChatHistoryEntry(role=h["role"], content=h["content"])
        for h in history
    ]
    return ChatHistoryResponse(conversation_id=conversation_id, history=entries)


@router.get("/chat/{conversation_id}/sources")
async def chat_sources(conversation_id: str, user=Depends(current_active_user)):
    """Return the sources from the last assistant response."""
    history = _conversations.get(conversation_id, [])
    if not history:
        return {"sources": []}
    last_user_msg = None
    for h in reversed(history):
        if h["role"] == "user":
            last_user_msg = h["content"]
            break
    if not last_user_msg:
        return {"sources": []}

    try:
        query_embedding = await embed_query(last_user_msg)
        sources = search(query_embedding)
        return {"sources": sources}
    except Exception as e:
        logger.error("chat_sources_failed conversation=%s error=%s", conversation_id, str(e), exc_info=True)
        return {"sources": [], "error": str(e)}
