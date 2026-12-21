"""Pydantic request and response models."""

from __future__ import annotations

from datetime import date as Date
from typing import Any

from pydantic import BaseModel, Field


class DocumentMetadata(BaseModel):
    document_type: str | None = None
    section: str | None = None
    date: Date | None = None
    domain: str | None = None
    source: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class IngestDocument(BaseModel):
    id: str | None = None
    title: str
    content: str
    document_type: str | None = None
    section: str | None = None
    date: Date | None = None
    domain: str | None = "advertising"
    source: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestRequest(BaseModel):
    documents: list[IngestDocument]
    replace_existing: bool = False


class IngestResponse(BaseModel):
    ingested_documents: int
    ingested_chunks: int
    document_ids: list[str]


class MetadataFilter(BaseModel):
    document_type: str | None = None
    section: str | None = None
    domain: str | None = None
    source: str | None = None
    date_from: Date | None = None
    date_to: Date | None = None


class RetrieveRequest(BaseModel):
    query: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=20)
    filters: MetadataFilter | None = None
    include_content: bool = True


class SourceMetadata(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    document_type: str | None = None
    section: str | None = None
    date: Date | None = None
    source: str | None = None
    score: float
    vector_score: float | None = None
    keyword_score: float | None = None
    rank: int


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    content: str
    metadata: SourceMetadata
    formatted: str | None = None


class RetrieveResponse(BaseModel):
    query: str
    chunks: list[RetrievedChunk]
    context: str
    sources: list[SourceMetadata]
    latency_ms: float


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=20)
    filters: MetadataFilter | None = None


class AskResponse(BaseModel):
    question: str
    answer: str
    context: str
    chunks: list[RetrievedChunk]
    sources: list[SourceMetadata]
    grounded: bool
    latency_ms: float
    model: str


class HealthResponse(BaseModel):
    status: str
    store: str
    embeddings: str
    generator: str
    documents: int
    chunks: int
