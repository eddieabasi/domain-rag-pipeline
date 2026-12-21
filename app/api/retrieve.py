"""Retrieve endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.models.schemas import RetrieveRequest, RetrieveResponse

router = APIRouter()


@router.post("/retrieve", response_model=RetrieveResponse)
async def retrieve(payload: RetrieveRequest, request: Request) -> RetrieveResponse:
    retriever = request.app.state.retriever
    result = await retriever.retrieve(
        payload.query,
        top_k=payload.top_k,
        filters=payload.filters,
    )
    chunks = result.chunks if payload.include_content else []
    return RetrieveResponse(
        query=result.query,
        chunks=chunks,
        context=result.context if payload.include_content else "",
        sources=result.sources,
        latency_ms=result.latency_ms,
    )
