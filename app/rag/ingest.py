"""Ingestion: chunk documents, embed them, and write the store."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from app.models.schemas import IngestDocument, IngestResponse
from app.rag.chunking import Chunk, chunk_document
from app.rag.embeddings import EmbeddingClient
from app.rag.store import ChunkStore

logger = logging.getLogger(__name__)

SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(value: str) -> str:
    slug = SLUG_RE.sub("-", value.lower()).strip("-")
    return slug or "document"


def document_id_for(document: IngestDocument) -> str:
    if document.id:
        return document.id
    if document.source:
        return slugify(Path(document.source).stem)
    return slugify(document.title)


async def ingest_documents(
    documents: list[IngestDocument],
    store: ChunkStore,
    embeddings: EmbeddingClient,
    *,
    chunk_size: int = 700,
    chunk_overlap: int = 80,
    replace_existing: bool = False,
) -> IngestResponse:
    if replace_existing:
        await store.clear()

    all_chunks: list[Chunk] = []
    document_ids: list[str] = []
    for document in documents:
        doc_id = document_id_for(document)
        document_ids.append(doc_id)
        chunks = chunk_document(
            document_id=doc_id,
            title=document.title,
            content=document.content,
            document_type=document.document_type,
            section=document.section,
            doc_date=document.date,
            domain=document.domain,
            source=document.source or doc_id,
            metadata=document.metadata,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        all_chunks.extend(chunks)

    vectors = await embeddings.embed_documents([chunk.content for chunk in all_chunks]) if all_chunks else []
    if all_chunks:
        await store.upsert(all_chunks, vectors)

    logger.info(
        "Ingested documents",
        extra={
            "documents": len(document_ids),
            "chunks": len(all_chunks),
            "document_ids": document_ids,
        },
    )
    return IngestResponse(
        ingested_documents=len(document_ids),
        ingested_chunks=len(all_chunks),
        document_ids=document_ids,
    )


def load_documents_from_dir(directory: str | Path) -> list[IngestDocument]:
    path = Path(directory)
    documents: list[IngestDocument] = []
    if not path.exists():
        return documents
    for file_path in sorted(path.glob("*.md")):
        content = file_path.read_text(encoding="utf-8")
        title = file_path.stem.replace("-", " ").title()
        for line in content.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        documents.append(
            IngestDocument(
                id=file_path.stem,
                title=title,
                content=content,
                source=file_path.name,
                domain="advertising",
            )
        )
    return documents


async def seed_sample_documents(
    store: ChunkStore,
    embeddings: EmbeddingClient,
    directory: str | Path,
    *,
    chunk_size: int,
    chunk_overlap: int,
) -> IngestResponse:
    documents = load_documents_from_dir(directory)
    return await ingest_documents(
        documents,
        store,
        embeddings,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        replace_existing=False,
    )
