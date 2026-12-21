"""Evaluation helpers for retrieval relevance, faithfulness, and latency."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import RetrievedChunk
from app.rag.embeddings import tokenize
from app.rag.generation import answer_is_grounded


@dataclass
class EvaluationResult:
    retrieval_hit: bool
    faithfulness: float
    grounded: bool
    latency_ms: float


def retrieval_hit(chunks: list[RetrievedChunk], expected_document_id: str) -> bool:
    return any(chunk.document_id == expected_document_id for chunk in chunks)


def faithfulness_score(answer: str, context: str) -> float:
    """Share of distinctive answer tokens that also appear in retrieved context."""
    answer_tokens = {token for token in tokenize(answer) if len(token) > 3}
    if not answer_tokens:
        return 0.0
    context_tokens = set(tokenize(context))
    return len(answer_tokens & context_tokens) / len(answer_tokens)


def evaluate_answer(
    *,
    chunks: list[RetrievedChunk],
    expected_document_id: str,
    answer: str,
    context: str,
    latency_ms: float,
) -> EvaluationResult:
    return EvaluationResult(
        retrieval_hit=retrieval_hit(chunks, expected_document_id),
        faithfulness=faithfulness_score(answer, context),
        grounded=answer_is_grounded(answer, chunks),
        latency_ms=latency_ms,
    )
