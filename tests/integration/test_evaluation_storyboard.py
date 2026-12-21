from fastapi.testclient import TestClient

from app.evaluation.metrics import evaluate_answer
from app.models.schemas import RetrievedChunk


def test_evaluation_storyboard_on_viewability_question(client: TestClient) -> None:
    question = "What is the MRC viewability threshold for display ads?"
    response = client.post("/ask", json={"question": question, "top_k": 5})
    assert response.status_code == 200
    body = response.json()
    chunks = [RetrievedChunk.model_validate(item) for item in body["chunks"]]
    result = evaluate_answer(
        chunks=chunks,
        expected_document_id="viewability-performance",
        answer=body["answer"],
        context=body["context"],
        latency_ms=body["latency_ms"],
    )
    assert result.retrieval_hit is True
    assert result.grounded is True
    assert result.faithfulness >= 0.5
    assert result.latency_ms < 2000
