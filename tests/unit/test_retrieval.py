import pytest

from app.models.schemas import MetadataFilter
from app.rag.embeddings import HashingEmbedder
from app.rag.ingest import seed_sample_documents
from app.rag.retrieval import HybridRetriever, reciprocal_rank_fusion
from app.rag.store import InMemoryChunkStore


async def _seeded_retriever() -> HybridRetriever:
    store = InMemoryChunkStore()
    embedder = HashingEmbedder(dim=256)
    await seed_sample_documents(
        store,
        embedder,
        "data/sample_docs",
        chunk_size=700,
        chunk_overlap=80,
    )
    return HybridRetriever(store, embedder, default_top_k=5, context_char_budget=6000)


def test_reciprocal_rank_fusion_prefers_items_ranked_high_in_both_lists() -> None:
    scores = reciprocal_rank_fusion([["a", "b", "c"], ["b", "a", "d"]])
    assert scores["a"] > scores["c"]
    assert scores["b"] > scores["d"]


@pytest.mark.asyncio
async def test_viewability_query_retrieves_performance_doc() -> None:
    retriever = await _seeded_retriever()
    result = await retriever.retrieve("What is the MRC viewability threshold for display ads?")
    assert result.chunks
    document_ids = [chunk.document_id for chunk in result.chunks]
    assert "viewability-performance" in document_ids
    assert "50 percent" in result.context
    assert result.sources[0].score > 0


@pytest.mark.asyncio
async def test_metadata_filter_limits_results_to_regulatory_docs() -> None:
    retriever = await _seeded_retriever()
    result = await retriever.retrieve(
        "What consent string is required for EEA traffic?",
        filters=MetadataFilter(document_type="regulatory"),
    )
    assert result.chunks
    assert all(chunk.metadata.document_type == "regulatory" for chunk in result.chunks)
    assert "TCF v2.2" in result.context


@pytest.mark.asyncio
async def test_frequency_cap_query_prefers_capping_rules() -> None:
    retriever = await _seeded_retriever()
    result = await retriever.retrieve("default user frequency cap per 24 hours")
    assert result.chunks[0].document_id == "frequency-capping-rules"
    assert "3 impressions" in result.context
