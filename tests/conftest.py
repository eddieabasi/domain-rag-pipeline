from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.rag.embeddings import HashingEmbedder
from app.rag.generation import MockGeminiClient
from app.rag.store import InMemoryChunkStore


@pytest.fixture
def settings() -> Settings:
    return Settings(
        use_mock_embeddings=True,
        use_mock_gemini=True,
        seed_sample_docs=True,
        sample_docs_dir="data/sample_docs",
        embedding_dim=256,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(
        settings,
        store=InMemoryChunkStore(),
        embeddings=HashingEmbedder(dim=settings.embedding_dim),
        generator=MockGeminiClient(),
        seed=True,
    )
    with TestClient(app) as test_client:
        yield test_client
