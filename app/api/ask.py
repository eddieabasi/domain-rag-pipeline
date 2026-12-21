"""Ask endpoint: retrieve context, then generate a grounded answer."""

from __future__ import annotations

import time

from fastapi import APIRouter, Request

from app.models.schemas import AskRequest, AskResponse
from app.rag.generation import answer_is_grounded

router = APIRouter()


@router.post("/ask", response_model=AskResponse)
async def ask(payload: AskRequest, request: Request) -> AskResponse:
    started = time.perf_counter()
    retriever = request.app.state.retriever
    generator = request.app.state.generator
    result = await retriever.retrieve(
        payload.question,
        top_k=payload.top_k,
        filters=payload.filters,
    )
    answer = await generator.generate(payload.question, result.context, result.chunks)
    latency_ms = (time.perf_counter() - started) * 1000
    return AskResponse(
        question=payload.question,
        answer=answer,
        context=result.context,
        chunks=result.chunks,
        sources=result.sources,
        grounded=answer_is_grounded(answer, result.chunks),
        latency_ms=latency_ms,
        model=generator.model_name,
    )
