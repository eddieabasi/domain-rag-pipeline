"""Format retrieved chunks for Gemini and enforce a context character budget."""

from __future__ import annotations

from app.models.schemas import RetrievedChunk, SourceMetadata
from app.rag.chunking import Chunk
from app.rag.store import StoredChunk


def format_chunk_block(chunk: Chunk, rank: int, score: float) -> str:
    date_value = chunk.date.isoformat() if chunk.date else "unknown"
    heading = chunk.heading or chunk.section or "body"
    header = (
        f"[{rank}] source={chunk.source or chunk.document_id} "
        f"title={chunk.title} type={chunk.document_type or 'unknown'} "
        f"section={chunk.section or 'unknown'} heading={heading} "
        f"date={date_value} score={score:.4f}"
    )
    return f"{header}\n{chunk.content.strip()}"


def summarize_extractively(text: str, budget: int) -> str:
    if len(text) <= budget:
        return text
    sentences = [part.strip() for part in text.replace("\n", " ").split(".") if part.strip()]
    kept: list[str] = []
    used = 0
    for sentence in sentences:
        addition = sentence + "."
        if used + len(addition) + 1 > budget:
            break
        kept.append(addition)
        used += len(addition) + 1
    if kept:
        return " ".join(kept)
    return text[: max(budget - 3, 0)] + "..."


def format_context(
    ranked: list[tuple[StoredChunk | Chunk, float] | RetrievedChunk],
    *,
    char_budget: int = 6000,
    summarize: bool = True,
) -> str:
    blocks: list[str] = []
    for index, item in enumerate(ranked, start=1):
        if isinstance(item, RetrievedChunk):
            chunk_text = item.content
            score = item.metadata.score
            header_source = item
            block = item.formatted or (
                f"[{index}] source={item.metadata.source or item.document_id} "
                f"title={item.title} score={score:.4f}\n{chunk_text}"
            )
            del header_source
        else:
            stored, score = item
            chunk = stored.chunk if hasattr(stored, "chunk") else stored
            block = format_chunk_block(chunk, index, score)  # type: ignore[arg-type]
        blocks.append(block)

    context = "\n\n".join(blocks)
    if len(context) <= char_budget:
        return context
    if summarize:
        return summarize_extractively(context, char_budget)
    return context[:char_budget]


def source_from_chunk(chunk: Chunk, *, score: float, rank: int, vector_score: float | None, keyword_score: float | None) -> SourceMetadata:
    return SourceMetadata(
        chunk_id=chunk.chunk_id,
        document_id=chunk.document_id,
        title=chunk.title,
        document_type=chunk.document_type,
        section=chunk.section,
        date=chunk.date,
        source=chunk.source,
        score=score,
        vector_score=vector_score,
        keyword_score=keyword_score,
        rank=rank,
    )
