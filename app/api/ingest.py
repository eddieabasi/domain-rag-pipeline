"""Ingest endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.models.schemas import IngestRequest, IngestResponse
from app.rag.ingest import ingest_documents

router = APIRouter()


@router.post("/ingest", response_model=IngestResponse)
async def ingest(payload: IngestRequest, request: Request) -> IngestResponse:
    settings = request.app.state.settings
    return await ingest_documents(
        payload.documents,
        request.app.state.store,
        request.app.state.embeddings,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        replace_existing=payload.replace_existing,
    )
