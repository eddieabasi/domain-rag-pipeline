from app.evaluation.metrics import evaluate_answer, faithfulness_score, retrieval_hit
from app.models.schemas import RetrievedChunk, SourceMetadata


def _chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="viewability-performance:0:abc",
        document_id="viewability-performance",
        title="Viewability and Performance Documentation",
        content="Display ads are viewable when at least 50 percent of pixels are in view for 1 continuous second.",
        metadata=SourceMetadata(
            chunk_id="viewability-performance:0:abc",
            document_id="viewability-performance",
            title="Viewability and Performance Documentation",
            score=0.4,
            rank=1,
        ),
    )


def test_retrieval_hit_detects_expected_document() -> None:
    assert retrieval_hit([_chunk()], "viewability-performance") is True
    assert retrieval_hit([_chunk()], "floor-price-rules") is False


def test_faithfulness_is_high_when_answer_uses_context_tokens() -> None:
    context = _chunk().content
    grounded = "Display ads are viewable at 50 percent of pixels for 1 continuous second."
    invented = "The default connected-TV floor is 18.00 USD CPM."
    assert faithfulness_score(grounded, context) > 0.6
    assert faithfulness_score(invented, context) < faithfulness_score(grounded, context)


def test_evaluate_answer_combines_relevance_faithfulness_and_latency() -> None:
    chunk = _chunk()
    result = evaluate_answer(
        chunks=[chunk],
        expected_document_id="viewability-performance",
        answer=chunk.content,
        context=chunk.content,
        latency_ms=12.5,
    )
    assert result.retrieval_hit is True
    assert result.grounded is True
    assert result.faithfulness > 0.8
    assert result.latency_ms == 12.5
