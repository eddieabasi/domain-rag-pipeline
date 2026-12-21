"""Gemini generation clients. The mock path is required to stay grounded in retrieved chunks."""

from __future__ import annotations

import logging
import re
from typing import Protocol

from app.models.schemas import RetrievedChunk
from app.prompts.templates import build_ask_prompt, build_messages
from app.rag.embeddings import tokenize

logger = logging.getLogger(__name__)

SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


class Generator(Protocol):
    model_name: str

    async def generate(self, question: str, context: str, chunks: list[RetrievedChunk]) -> str: ...


def _sentences(text: str) -> list[str]:
    parts = [part.strip() for part in SENTENCE_RE.split(text.replace("\n", " ")) if part.strip()]
    return parts or ([text.strip()] if text.strip() else [])


class MockGeminiClient:
    """Local generator used by tests and offline runs.

    The answer is assembled from retrieved chunk sentences that overlap the
    question. A mock that ignored chunks would return the same text for every
    context and fail the grounding tests.
    """

    model_name = "mock-gemini"

    async def generate(self, question: str, context: str, chunks: list[RetrievedChunk]) -> str:
        if not chunks:
            return (
                "The retrieved sources do not cover the question. "
                "No context chunks were available."
            )

        query_tokens = set(tokenize(question))
        scored: list[tuple[int, str, RetrievedChunk]] = []
        for chunk in chunks:
            for sentence in _sentences(chunk.content):
                overlap = len(query_tokens & set(tokenize(sentence)))
                scored.append((overlap, sentence, chunk))
        scored.sort(key=lambda item: (item[0], len(item[1])), reverse=True)

        selected: list[str] = []
        used_chunks: list[RetrievedChunk] = []
        for overlap, sentence, chunk in scored:
            if overlap == 0 and selected:
                continue
            if sentence in selected:
                continue
            selected.append(sentence)
            if chunk not in used_chunks:
                used_chunks.append(chunk)
            if len(selected) >= 3:
                break

        if not selected:
            top = chunks[0]
            selected = _sentences(top.content)[:2] or [top.content]
            used_chunks = [top]

        sources = ", ".join(
            sorted({chunk.metadata.source or chunk.document_id for chunk in used_chunks})
        )
        facts = " ".join(selected)
        # Include a distinctive span from the top chunk so answers change when
        # retrieval changes even if sentence overlap is weak.
        anchor = chunks[0].content.strip().splitlines()[0][:180]
        return (
            f"Based on retrieved context from {sources}: {facts} "
            f"Primary source span: {anchor}"
        )


class VertexGeminiClient:
    model_name: str

    def __init__(self, project_id: str, location: str, model: str) -> None:
        self.project_id = project_id
        self.location = location
        self.model_name = model
        self._client = None

    def _load(self) -> None:
        if self._client is not None:
            return
        try:
            from google import genai  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("Gemini calls require the optional extra: uv sync --extra vertex") from exc
        self._client = genai.Client(vertexai=True, project=self.project_id, location=self.location)

    async def generate(self, question: str, context: str, chunks: list[RetrievedChunk]) -> str:
        self._load()
        prompt = build_ask_prompt(question, context)
        response = self._client.models.generate_content(  # type: ignore[union-attr]
            model=self.model_name,
            contents=prompt,
        )
        text = getattr(response, "text", None)
        if not text:
            raise RuntimeError("Gemini returned an empty response")
        return text


class LiteLLMGenerator:
    """Optional LiteLLM router. Messages follow the chat-completions format."""

    def __init__(self, model: str) -> None:
        self.model_name = model

    async def generate(self, question: str, context: str, chunks: list[RetrievedChunk]) -> str:
        try:
            import litellm  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError("LiteLLM routing requires: uv sync --extra litellm") from exc
        messages = build_messages(question, context)
        response = await litellm.acompletion(model=self.model_name, messages=messages)
        return response.choices[0].message.content


def build_generator(settings: object) -> Generator:
    litellm_model = str(getattr(settings, "litellm_model", "") or "")
    if litellm_model:
        logger.info("Using LiteLLM generator", extra={"model": litellm_model})
        return LiteLLMGenerator(litellm_model)
    if bool(getattr(settings, "use_mock_gemini", True)):
        logger.info("Using mock Gemini generator")
        return MockGeminiClient()
    project_id = str(getattr(settings, "gcp_project_id", "") or "")
    if not project_id:
        raise RuntimeError("GCP_PROJECT_ID is required when USE_MOCK_GEMINI is false")
    return VertexGeminiClient(
        project_id=project_id,
        location=str(getattr(settings, "vertex_location", "us-central1")),
        model=str(getattr(settings, "gemini_model", "gemini-2.0-flash-001")),
    )


def answer_is_grounded(answer: str, chunks: list[RetrievedChunk]) -> bool:
    if not chunks:
        return "do not cover" in answer.lower() or "no context" in answer.lower()
    answer_tokens = set(tokenize(answer))
    for chunk in chunks:
        overlap = answer_tokens & set(tokenize(chunk.content))
        distinctive = {token for token in overlap if len(token) > 3}
        if len(distinctive) >= 2:
            return True
    return False
