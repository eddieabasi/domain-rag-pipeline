from app.rag.chunking import Chunk
from app.rag.context import format_chunk_block, format_context, summarize_extractively
from app.rag.store import StoredChunk


def _chunk(content: str) -> Chunk:
    return Chunk(
        chunk_id="doc:0:abc",
        document_id="doc",
        title="Viewability",
        content=content,
        document_type="performance",
        section="viewability",
        source="viewability-performance.md",
        heading="MRC Viewability Thresholds",
    )


def test_format_chunk_block_includes_source_attribution() -> None:
    block = format_chunk_block(_chunk("Display ads need 50 percent of pixels."), 1, 0.42)
    assert "source=viewability-performance.md" in block
    assert "type=performance" in block
    assert "50 percent of pixels" in block


def test_format_context_respects_budget_with_summarization() -> None:
    stored = StoredChunk(chunk=_chunk("Sentence one is long. " * 40), embedding=[0.1, 0.2])
    context = format_context([(stored, 0.9)], char_budget=80, summarize=True)
    assert len(context) <= 80


def test_summarize_extractively_keeps_leading_sentences() -> None:
    text = "First fact stays. Second fact stays. Third fact should drop because the budget is small."
    summary = summarize_extractively(text, 40)
    assert summary.startswith("First fact stays.")
    assert len(summary) <= 40
