from pathlib import Path

import pytest

from app.rag.embeddings import HashingEmbedder, cosine_similarity
from app.rag.ingest import ingest_documents, load_documents_from_dir, seed_sample_documents
from app.rag.store import InMemoryChunkStore
from app.models.schemas import IngestDocument


@pytest.mark.asyncio
async def test_hashing_embeddings_are_normalized_and_deterministic() -> None:
    embedder = HashingEmbedder(dim=64)
    first = await embedder.embed_query("MRC viewability 50 percent")
    second = await embedder.embed_query("MRC viewability 50 percent")
    other = await embedder.embed_query("frequency cap household graph")
    assert first == second
    assert cosine_similarity(first, second) == pytest.approx(1.0)
    assert cosine_similarity(first, other) < 0.99


@pytest.mark.asyncio
async def test_ingest_writes_chunks_and_vectors() -> None:
    store = InMemoryChunkStore()
    embedder = HashingEmbedder(dim=64)
    result = await ingest_documents(
        [
            IngestDocument(
                id="floors",
                title="Floor Price Rules",
                content="# Floor Price Rules\n\ndocument_type: rule\nsection: pricing\ndate: 2026-03-28\n\n## Default Floors\n\nThe default connected-TV floor is 18.00 USD CPM.",
                source="floor-price-rules.md",
            )
        ],
        store,
        embedder,
    )
    assert result.ingested_documents == 1
    assert result.ingested_chunks >= 1
    assert await store.count_chunks() == result.ingested_chunks
    stored = await store.all_chunks()
    assert stored[0].chunk.document_type == "rule"
    assert stored[0].embedding


def test_sample_docs_load_from_disk() -> None:
    docs = load_documents_from_dir(Path("data/sample_docs"))
    ids = {doc.id for doc in docs}
    assert "viewability-performance" in ids
    assert "consent-regulatory-notes" in ids
    assert len(docs) >= 7


@pytest.mark.asyncio
async def test_seed_sample_documents_indexes_domain_corpus() -> None:
    store = InMemoryChunkStore()
    result = await seed_sample_documents(
        store,
        HashingEmbedder(dim=64),
        "data/sample_docs",
        chunk_size=700,
        chunk_overlap=80,
    )
    assert result.ingested_documents >= 7
    assert await store.count_documents() >= 7
