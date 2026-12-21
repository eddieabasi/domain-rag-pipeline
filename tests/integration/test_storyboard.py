from fastapi.testclient import TestClient


def test_end_to_end_query_retrieve_generate_storyboard(client: TestClient) -> None:
    question = "What is the MRC viewability threshold for display ads?"

    retrieve = client.post("/retrieve", json={"query": question, "top_k": 5})
    assert retrieve.status_code == 200
    retrieved = retrieve.json()
    assert retrieved["chunks"]
    assert any(chunk["document_id"] == "viewability-performance" for chunk in retrieved["chunks"])
    assert "50 percent" in retrieved["context"]
    assert "1 continuous second" in retrieved["context"]

    ask = client.post("/ask", json={"question": question, "top_k": 5})
    assert ask.status_code == 200
    answered = ask.json()
    assert answered["grounded"] is True
    assert "50 percent" in answered["answer"]
    assert answered["sources"]
    assert answered["model"] == "mock-gemini"
    assert any(source["document_id"] == "viewability-performance" for source in answered["sources"])
