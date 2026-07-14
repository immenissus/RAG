import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    filename: str
    status: str = "processing"
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


class ChatRequest(BaseModel):
    query: str
    conversation_id: str | None = None
    document_ids: list[str] | None = None


class SourceChunk(BaseModel):
    document_id: str
    filename: str
    page: int
    chunk_text: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    conversation_id: str


class ChatHistoryEntry(BaseModel):
    role: str
    content: str
    sources: list[SourceChunk] | None = None


class ChatHistoryResponse(BaseModel):
    conversation_id: str
    history: list[ChatHistoryEntry]
