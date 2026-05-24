from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    question: str = Field(min_length=1, max_length=4000)
    history: list[ChatMessage] = Field(default_factory=list)


class SourceItem(BaseModel):
    document_name: str
    chunk_id: str
    page_number: int | None = None
    score: float | None = None
    preview: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceItem] = Field(default_factory=list)


class UploadResponse(BaseModel):
    session_id: str
    filename: str
    chunks_indexed: int
    total_documents: int
    total_chunks: int


class SessionDocument(BaseModel):
    filename: str
    uploaded_at: datetime
    chunks_indexed: int


class SessionSummary(BaseModel):
    session_id: str
    ready: bool
    documents: list[SessionDocument] = Field(default_factory=list)
    total_chunks: int = 0


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    environment: str
    openai_configured: bool
