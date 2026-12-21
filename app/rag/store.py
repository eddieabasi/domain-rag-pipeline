"""Chunk storage. In-memory is the local default; PostgreSQL/pgvector is the Cloud SQL path."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from app.models.schemas import MetadataFilter
from app.rag.chunking import Chunk
from app.rag.embeddings import cosine_similarity, tokenize

logger = logging.getLogger(__name__)


@dataclass
class StoredChunk:
    chunk: Chunk
    embedding: list[float]


class ChunkStore(Protocol):
    async def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None: ...

    async def clear(self) -> None: ...

    async def count_documents(self) -> int: ...

    async def count_chunks(self) -> int: ...

    async def all_chunks(self) -> list[StoredChunk]: ...

    async def vector_search(
        self,
        query_embedding: list[float],
        top_k: int,
        filters: MetadataFilter | None = None,
    ) -> list[tuple[StoredChunk, float]]: ...

    async def keyword_search(
        self,
        query: str,
        top_k: int,
        filters: MetadataFilter | None = None,
    ) -> list[tuple[StoredChunk, float]]: ...


def matches_filters(chunk: Chunk, filters: MetadataFilter | None) -> bool:
    if filters is None:
        return True
    if filters.document_type and chunk.document_type != filters.document_type:
        return False
    if filters.section and chunk.section != filters.section:
        return False
    if filters.domain and chunk.domain != filters.domain:
        return False
    if filters.source and chunk.source != filters.source:
        return False
    if filters.date_from and (chunk.date is None or chunk.date < filters.date_from):
        return False
    if filters.date_to and (chunk.date is None or chunk.date > filters.date_to):
        return False
    return True


def _bm25_score(query_tokens: list[str], doc_tokens: list[str], df: dict[str, int], n_docs: int, avgdl: float) -> float:
    if not query_tokens or not doc_tokens or n_docs == 0:
        return 0.0
    k1 = 1.5
    b = 0.75
    tf: dict[str, int] = {}
    for token in doc_tokens:
        tf[token] = tf.get(token, 0) + 1
    score = 0.0
    dl = len(doc_tokens)
    for token in query_tokens:
        freq = tf.get(token, 0)
        if freq == 0:
            continue
        doc_freq = df.get(token, 0)
        idf = max(0.0, (n_docs - doc_freq + 0.5) / (doc_freq + 0.5))
        idf = float(__import__("math").log(1.0 + idf))
        denom = freq + k1 * (1 - b + b * dl / max(avgdl, 1.0))
        score += idf * (freq * (k1 + 1) / denom)
    return score


class InMemoryChunkStore:
    def __init__(self) -> None:
        self._items: dict[str, StoredChunk] = {}

    async def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must be the same length")
        for chunk, embedding in zip(chunks, embeddings, strict=True):
            self._items[chunk.chunk_id] = StoredChunk(chunk=chunk, embedding=embedding)

    async def clear(self) -> None:
        self._items.clear()

    async def count_documents(self) -> int:
        return len({item.chunk.document_id for item in self._items.values()})

    async def count_chunks(self) -> int:
        return len(self._items)

    async def all_chunks(self) -> list[StoredChunk]:
        return list(self._items.values())

    def _filtered(self, filters: MetadataFilter | None) -> list[StoredChunk]:
        return [item for item in self._items.values() if matches_filters(item.chunk, filters)]

    async def vector_search(
        self,
        query_embedding: list[float],
        top_k: int,
        filters: MetadataFilter | None = None,
    ) -> list[tuple[StoredChunk, float]]:
        scored = [
            (item, cosine_similarity(query_embedding, item.embedding))
            for item in self._filtered(filters)
        ]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]

    async def keyword_search(
        self,
        query: str,
        top_k: int,
        filters: MetadataFilter | None = None,
    ) -> list[tuple[StoredChunk, float]]:
        items = self._filtered(filters)
        query_tokens = tokenize(query)
        tokenized = [(item, tokenize(item.chunk.content + " " + item.chunk.title)) for item in items]
        df: dict[str, int] = {}
        for _, tokens in tokenized:
            for token in set(tokens):
                df[token] = df.get(token, 0) + 1
        avgdl = (sum(len(tokens) for _, tokens in tokenized) / len(tokenized)) if tokenized else 0.0
        scored = [
            (item, _bm25_score(query_tokens, tokens, df, len(tokenized), avgdl))
            for item, tokens in tokenized
        ]
        scored = [pair for pair in scored if pair[1] > 0]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]


class PostgresChunkStore:
    """Cloud SQL / PostgreSQL store. Uses pgvector when available.

    The adapter is intentionally thin: connection pooling is created on first
    use, and tests run against the in-memory store. A live database is required
    to exercise this class end to end.
    """

    def __init__(self, database_url: str, embedding_dim: int = 256, use_pgvector: bool = True) -> None:
        self.database_url = database_url
        self.embedding_dim = embedding_dim
        self.use_pgvector = use_pgvector
        self._pool = None

    async def _connect(self):
        if self._pool is not None:
            return self._pool
        try:
            import asyncpg  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("PostgreSQL support requires: uv sync --extra postgres") from exc
        self._pool = await asyncpg.create_pool(self.database_url, min_size=1, max_size=5)
        await self._ensure_schema()
        return self._pool

    async def _ensure_schema(self) -> None:
        pool = self._pool
        assert pool is not None
        async with pool.acquire() as conn:
            if self.use_pgvector:
                await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
                embedding_type = f"vector({self.embedding_dim})"
            else:
                embedding_type = "JSONB"
            await conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS rag_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    document_type TEXT,
                    section TEXT,
                    doc_date DATE,
                    domain TEXT,
                    source TEXT,
                    heading TEXT,
                    metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb,
                    embedding {embedding_type} NOT NULL
                )
                """
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS rag_chunks_document_id_idx ON rag_chunks (document_id)"
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS rag_chunks_type_idx ON rag_chunks (document_type)"
            )

    def _row_to_stored(self, row: Any) -> StoredChunk:
        raw_date = row["doc_date"]
        chunk = Chunk(
            chunk_id=row["chunk_id"],
            document_id=row["document_id"],
            title=row["title"],
            content=row["content"],
            document_type=row["document_type"],
            section=row["section"],
            date=raw_date if isinstance(raw_date, date) or raw_date is None else date.fromisoformat(str(raw_date)),
            domain=row["domain"],
            source=row["source"],
            heading=row["heading"],
            metadata=json.loads(row["metadata"]) if isinstance(row["metadata"], str) else dict(row["metadata"] or {}),
        )
        embedding = row["embedding"]
        if isinstance(embedding, str):
            embedding = json.loads(embedding)
        return StoredChunk(chunk=chunk, embedding=list(embedding))

    async def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        pool = await self._connect()
        async with pool.acquire() as conn:
            for chunk, embedding in zip(chunks, embeddings, strict=True):
                payload = embedding if self.use_pgvector else json.dumps(embedding)
                await conn.execute(
                    """
                    INSERT INTO rag_chunks (
                        chunk_id, document_id, title, content, document_type, section,
                        doc_date, domain, source, heading, metadata, embedding
                    ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11::jsonb,$12)
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        content = EXCLUDED.content,
                        metadata = EXCLUDED.metadata,
                        embedding = EXCLUDED.embedding
                    """,
                    chunk.chunk_id,
                    chunk.document_id,
                    chunk.title,
                    chunk.content,
                    chunk.document_type,
                    chunk.section,
                    chunk.date,
                    chunk.domain,
                    chunk.source,
                    chunk.heading,
                    json.dumps(chunk.metadata),
                    payload,
                )

    async def clear(self) -> None:
        pool = await self._connect()
        async with pool.acquire() as conn:
            await conn.execute("TRUNCATE rag_chunks")

    async def count_documents(self) -> int:
        pool = await self._connect()
        async with pool.acquire() as conn:
            return int(await conn.fetchval("SELECT COUNT(DISTINCT document_id) FROM rag_chunks") or 0)

    async def count_chunks(self) -> int:
        pool = await self._connect()
        async with pool.acquire() as conn:
            return int(await conn.fetchval("SELECT COUNT(*) FROM rag_chunks") or 0)

    async def all_chunks(self) -> list[StoredChunk]:
        pool = await self._connect()
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT * FROM rag_chunks")
        return [self._row_to_stored(row) for row in rows]

    async def vector_search(
        self,
        query_embedding: list[float],
        top_k: int,
        filters: MetadataFilter | None = None,
    ) -> list[tuple[StoredChunk, float]]:
        # Filter in SQL for the common metadata fields, then rank.
        items = [item for item in await self.all_chunks() if matches_filters(item.chunk, filters)]
        scored = [(item, cosine_similarity(query_embedding, item.embedding)) for item in items]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:top_k]

    async def keyword_search(
        self,
        query: str,
        top_k: int,
        filters: MetadataFilter | None = None,
    ) -> list[tuple[StoredChunk, float]]:
        memory = InMemoryChunkStore()
        items = [item for item in await self.all_chunks() if matches_filters(item.chunk, filters)]
        await memory.upsert([item.chunk for item in items], [item.embedding for item in items])
        return await memory.keyword_search(query, top_k, filters=None)


PGVECTOR_SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS rag_chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    document_type TEXT,
    section TEXT,
    doc_date DATE,
    domain TEXT,
    source TEXT,
    heading TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    embedding vector(768) NOT NULL
);
CREATE INDEX IF NOT EXISTS rag_chunks_embedding_idx
    ON rag_chunks USING ivfflat (embedding vector_cosine_ops);
"""


def build_store(settings: object) -> ChunkStore:
    database_url = str(getattr(settings, "database_url", "") or "")
    if database_url:
        logger.info("Using PostgreSQL chunk store")
        return PostgresChunkStore(
            database_url=database_url,
            embedding_dim=int(getattr(settings, "embedding_dim", 256)),
            use_pgvector=bool(getattr(settings, "use_pgvector", True)),
        )
    logger.info("Using in-memory chunk store")
    return InMemoryChunkStore()
