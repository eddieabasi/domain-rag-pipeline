import pytest

from app.models.schemas import RetrievedChunk, SourceMetadata
from app.rag.generation import MockGeminiClient, answer_is_grounded


def _chunk(chunk_id: str, document_id: str, content: str, source: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        document_id=document_id,
        title=document_id,
        content=content,
        metadata=SourceMetadata(
            chunk_id=chunk_id,
            document_id=document_id,
            title=document_id,
            source=source,
            score=0.5,
            rank=1,
        ),
    )


@pytest.mark.asyncio
async def test_mock_gemini_uses_retrieved_chunks() -> None:
    """Fails if the mock ignores retrieved chunks and returns a constant answer."""
    generator = MockGeminiClient()
    question = "What rule applies?"
    capping = [
        _chunk(
            "c1",
            "frequency-capping-rules",
            "The default user frequency cap is 3 impressions per campaign per 24 hours.",
            "frequency-capping-rules.md",
        )
    ]
    floors = [
        _chunk(
            "f1",
            "floor-price-rules",
            "The default connected-TV floor is 18.00 USD CPM.",
            "floor-price-rules.md",
        )
    ]
    answer_caps = await generator.generate(question, capping[0].content, capping)
    answer_floors = await generator.generate(question, floors[0].content, floors)

    assert answer_caps != answer_floors
    assert "3 impressions" in answer_caps
    assert "18.00 USD CPM" in answer_floors
    assert "frequency-capping-rules.md" in answer_caps
    assert "floor-price-rules.md" in answer_floors


@pytest.mark.asyncio
async def test_mock_gemini_without_chunks_does_not_invent_facts() -> None:
    generator = MockGeminiClient()
    answer = await generator.generate("What is the CTV floor?", "", [])
    assert "18.00" not in answer
    assert "do not cover" in answer.lower()


def test_grounding_detects_answers_copied_from_chunks() -> None:
    chunks = [
        _chunk(
            "v1",
            "viewability-performance",
            "Display ads are viewable when at least 50 percent of pixels are in view for 1 continuous second.",
            "viewability-performance.md",
        )
    ]
    grounded = "Display ads are viewable when at least 50 percent of pixels are in view for 1 continuous second."
    ungrounded = "The capital of France is Paris and the weather is mild."
    assert answer_is_grounded(grounded, chunks) is True
    assert answer_is_grounded(ungrounded, chunks) is False
