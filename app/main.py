"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.api.ask import router as ask_router
from app.api.ingest import router as ingest_router
from app.api.retrieve import router as retrieve_router
from app.config import Settings, get_settings
from app.models.schemas import HealthResponse
from app.rag.embeddings import EmbeddingClient, build_embedding_client
from app.rag.generation import Generator, build_generator
from app.rag.ingest import seed_sample_documents
from app.rag.retrieval import HybridRetriever
from app.rag.store import ChunkStore, build_store

logger = logging.getLogger(__name__)


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def create_app(
    settings: Settings | None = None,
    *,
    store: ChunkStore | None = None,
    embeddings: EmbeddingClient | None = None,
    generator: Generator | None = None,
    seed: bool | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings
        app.state.store = store or build_store(settings)
        app.state.embeddings = embeddings or build_embedding_client(settings)
        app.state.generator = generator or build_generator(settings)
        app.state.retriever = HybridRetriever(
            app.state.store,
            app.state.embeddings,
            default_top_k=settings.retrieval_top_k,
            context_char_budget=settings.context_char_budget,
        )
        should_seed = settings.seed_sample_docs if seed is None else seed
        if should_seed and await app.state.store.count_chunks() == 0:
            docs_dir = Path(settings.sample_docs_dir)
            if not docs_dir.is_absolute():
                docs_dir = Path.cwd() / docs_dir
            await seed_sample_documents(
                app.state.store,
                app.state.embeddings,
                docs_dir,
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
            )
        logger.info(
            "RAG pipeline ready",
            extra={
                "store": settings.store_backend(),
                "chunks": await app.state.store.count_chunks(),
            },
        )
        yield

    app = FastAPI(
        title="Domain-Specific RAG Pipeline",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(retrieve_router)
    app.include_router(ask_router)
    app.include_router(ingest_router)

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        current_store: ChunkStore = app.state.store
        current_generator = app.state.generator
        return HealthResponse(
            status="ok",
            store=settings.store_backend(),
            embeddings="mock-hashing" if settings.use_mock_embeddings else "vertex",
            generator=current_generator.model_name,
            documents=await current_store.count_documents(),
            chunks=await current_store.count_chunks(),
        )

    return app


app = create_app()
