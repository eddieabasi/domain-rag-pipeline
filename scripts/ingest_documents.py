"""Seed the configured store from markdown files in data/sample_docs."""

from __future__ import annotations

import argparse
import asyncio
import logging
from pathlib import Path

from app.config import get_settings
from app.rag.embeddings import build_embedding_client
from app.rag.ingest import seed_sample_documents
from app.rag.store import build_store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest domain documents into the RAG store")
    parser.add_argument("--dir", default=None, help="Directory of markdown documents")
    args = parser.parse_args()

    settings = get_settings()
    store = build_store(settings)
    embeddings = build_embedding_client(settings)
    directory = Path(args.dir or settings.sample_docs_dir)
    result = await seed_sample_documents(
        store,
        embeddings,
        directory,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    print(
        f"Ingested {result.ingested_documents} documents and {result.ingested_chunks} chunks "
        f"from {directory}"
    )


if __name__ == "__main__":
    asyncio.run(main())
