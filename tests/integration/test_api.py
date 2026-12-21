from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models.schemas import RetrievedChunk
from app.rag.embeddings import HashingEmbedder
from app.rag.generation import Generator, MockGeminiClient
from app.rag.store import InMemoryChunkStore


def test_health_reports_seeded_memory_store(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["store"] == "memory"
    assert body["embeddings"] == "mock-hashing"
    assert body["generator"] == "mock-gemini"
    assert body["documents"] >= 7
    assert body["chunks"] >= 7


def test_retrieve_returns_context_and_sources(client: TestClient) -> None:
    response = client.post(
        "/retrieve",
        json={"query": "MRC viewability threshold for display ads", "top_k": 5},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["chunks"]
    assert body["sources"]
    assert "50 percent" in body["context"]
    assert body["latency_ms"] >= 0


def test_retrieve_applies_metadata_filters(client: TestClient) -> None:
    response = client.post(
        "/retrieve",
        json={
            "query": "consent string for EEA traffic",
            "filters": {"document_type": "regulatory"},
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["chunks"]
    assert all(chunk["metadata"]["document_type"] == "regulatory" for chunk in body["chunks"])


def test_ingest_adds_a_new_document(client: TestClient) -> None:
    before = client.get("/health").json()["documents"]
    response = client.post(
        "/ingest",
        json={
            "documents": [
                {
                    "id": "custom-pod-rules",
                    "title": "Custom Pod Rules",
                    "content": "# Custom Pod Rules\n\ndocument_type: rule\nsection: pods\ndate: 2026-08-01\n\n## Separation\n\nCustom pods block two ads from the same advertiser category.",
                    "document_type": "rule",
                    "section": "pods",
                    "source": "custom-pod-rules.md",
                }
            ]
        },
    )
    assert response.status_code == 200
    assert response.json()["ingested_documents"] == 1
    after = client.get("/health").json()["documents"]
    assert after == before + 1


class ConstantGenerator:
    """Broken mock used to prove the grounding contract."""

    model_name = "constant-mock"

    async def generate(self, question: str, context: str, chunks: list[RetrievedChunk]) -> str:
        return "This answer ignores retrieved chunks."


def _client_with_docs(documents: list[dict], generator: Generator | None = None) -> TestClient:
    settings = Settings(
        use_mock_embeddings=True,
        use_mock_gemini=True,
        seed_sample_docs=False,
        embedding_dim=256,
    )
    app = create_app(
        settings,
        store=InMemoryChunkStore(),
        embeddings=HashingEmbedder(dim=256),
        generator=generator or MockGeminiClient(),
        seed=False,
    )
    test_client = TestClient(app)
    test_client.__enter__()
    ingest = test_client.post("/ingest", json={"documents": documents, "replace_existing": True})
    assert ingest.status_code == 200
    return test_client


def test_ask_answers_change_when_retrieved_context_changes() -> None:
    question = "What rule applies to this inventory?"
    capping_docs = [
        {
            "id": "frequency-capping-rules",
            "title": "Frequency Capping Rules",
            "content": (
                "# Frequency Capping Rules\n\n"
                "The default user frequency cap is 3 impressions per campaign per 24 hours."
            ),
            "document_type": "rule",
            "source": "frequency-capping-rules.md",
        }
    ]
    floor_docs = [
        {
            "id": "floor-price-rules",
            "title": "Floor Price Rules",
            "content": (
                "# Floor Price Rules\n\n"
                "The default connected-TV floor is 18.00 USD CPM."
            ),
            "document_type": "rule",
            "source": "floor-price-rules.md",
        }
    ]

    capping_client = _client_with_docs(capping_docs)
    floor_client = _client_with_docs(floor_docs)
    try:
        capping_answer = capping_client.post("/ask", json={"question": question}).json()
        floor_answer = floor_client.post("/ask", json={"question": question}).json()
    finally:
        capping_client.__exit__(None, None, None)
        floor_client.__exit__(None, None, None)

    assert capping_answer["answer"] != floor_answer["answer"]
    assert "3 impressions" in capping_answer["answer"]
    assert "18.00 USD CPM" in floor_answer["answer"]
    assert capping_answer["grounded"] is True
    assert floor_answer["grounded"] is True


def test_ask_fails_if_generator_ignores_retrieved_chunks() -> None:
    """The /ask path must not be allowed to return a context-blind constant answer."""
    question = "What rule applies to this inventory?"
    docs = [
        {
            "id": "frequency-capping-rules",
            "title": "Frequency Capping Rules",
            "content": "The default user frequency cap is 3 impressions per campaign per 24 hours.",
            "source": "frequency-capping-rules.md",
        }
    ]
    client = _client_with_docs(docs, generator=ConstantGenerator())
    try:
        body = client.post("/ask", json={"question": question}).json()
    finally:
        client.__exit__(None, None, None)

    assert "3 impressions" in body["context"]
    assert body["grounded"] is False
    assert "3 impressions" not in body["answer"]
