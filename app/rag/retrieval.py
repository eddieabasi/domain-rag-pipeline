"""Hybrid retrieval: vector similarity, BM25 keywords, metadata filters, RRF."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from app.models.schemas import MetadataFilter, RetrievedChunk, SourceMetadata
from app.rag.context import format_chunk_block, format_context, source_from_chunk
from app.rag.embeddings import EmbeddingClient
from app.rag.store import ChunkStore, StoredChunk

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    query: str
    chunks: list[RetrievedChunk]
    context: str
    sources: list[SourceMetadata]
    latency_ms: float


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]],
    *,
    k: int = 60,
) -> dict[str, float]:
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return scores


class HybridRetriever:
    def __init__(
        self,
        store: ChunkStore,
        embeddings: EmbeddingClient,
        *,
        default_top_k: int = 5,
        context_char_budget: int = 6000,
        candidate_multiplier: int = 4,
    ) -> None:
        self.store = store
        self.embeddings = embeddings
        self.default_top_k = default_top_k
        self.context_char_budget = context_char_budget
        self.candidate_multiplier = candidate_multiplier

    async def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        filters: MetadataFilter | None = None,
    ) -> RetrievalResult:
        started = time.perf_counter()
        limit = top_k or self.default_top_k
        candidate_k = max(limit * self.candidate_multiplier, limit)

        query_embedding = await self.embeddings.embed_query(query)
        vector_hits = await self.store.vector_search(query_embedding, candidate_k, filters)
        keyword_hits = await self.store.keyword_search(query, candidate_k, filters)

        by_id: dict[str, StoredChunk] = {}
        vector_scores: dict[str, float] = {}
        keyword_scores: dict[str, float] = {}
        for item, score in vector_hits:
            by_id[item.chunk.chunk_id] = item
            vector_scores[item.chunk.chunk_id] = score
        for item, score in keyword_hits:
            by_id[item.chunk.chunk_id] = item
            keyword_scores[item.chunk.chunk_id] = score

        fused = reciprocal_rank_fusion(
            [
                [item.chunk.chunk_id for item, _ in vector_hits],
                [item.chunk.chunk_id for item, _ in keyword_hits],
            ]
        )
        ordered_ids = sorted(fused, key=lambda chunk_id: fused[chunk_id], reverse=True)[:limit]

        retrieved: list[RetrievedChunk] = []
        sources: list[SourceMetadata] = []
        for rank, chunk_id in enumerate(ordered_ids, start=1):
            stored = by_id[chunk_id]
            score = fused[chunk_id]
            metadata = source_from_chunk(
                stored.chunk,
                score=score,
                rank=rank,
                vector_score=vector_scores.get(chunk_id),
                keyword_score=keyword_scores.get(chunk_id),
            )
            formatted = format_chunk_block(stored.chunk, rank, score)
            retrieved.append(
                RetrievedChunk(
                    chunk_id=stored.chunk.chunk_id,
                    document_id=stored.chunk.document_id,
                    title=stored.chunk.title,
                    content=stored.chunk.content,
                    metadata=metadata,
                    formatted=formatted,
                )
            )
            sources.append(metadata)

        context = format_context(retrieved, char_budget=self.context_char_budget)
        latency_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "retrieval_decision",
            extra={
                "query": query,
                "filters": filters.model_dump() if filters else None,
                "top_k": limit,
                "selected": [
                    {
                        "chunk_id": source.chunk_id,
                        "document_id": source.document_id,
                        "score": round(source.score, 6),
                        "vector_score": source.vector_score,
                        "keyword_score": source.keyword_score,
                    }
                    for source in sources
                ],
                "latency_ms": round(latency_ms, 3),
            },
        )
        return RetrievalResult(
            query=query,
            chunks=retrieved,
            context=context,
            sources=sources,
            latency_ms=latency_ms,
        )
