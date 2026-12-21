"""Embedding clients. Vertex AI is used in production; hashing is used locally."""

from __future__ import annotations

import hashlib
import itertools
import logging
import math
import re
from typing import Protocol

import numpy as np

logger = logging.getLogger(__name__)

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[./_-][a-z0-9]+)*", re.IGNORECASE)


class EmbeddingClient(Protocol):
    dim: int

    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_RE.findall(text)]


def _stable_hash(token: str) -> int:
    digest = hashlib.sha256(token.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "little")


def l2_normalize(vector: list[float]) -> list[float]:
    array = np.asarray(vector, dtype=np.float64)
    norm = float(np.linalg.norm(array))
    if norm == 0.0:
        return array.tolist()
    return (array / norm).tolist()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    a = np.asarray(left, dtype=np.float64)
    b = np.asarray(right, dtype=np.float64)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


class HashingEmbedder:
    """Deterministic local embeddings for tests and offline development.

    Tokens and bigrams are hashed into a fixed-width vector. This is not a
    substitute for Vertex AI quality, but it keeps retrieval testable without
    network calls and produces different vectors for different texts.
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        tokens = tokenize(text)
        features = tokens + [f"{a}_{b}" for a, b in itertools.pairwise(tokens)]
        for feature in features:
            index = _stable_hash(feature) % self.dim
            sign = 1.0 if _stable_hash(f"sign:{feature}") % 2 == 0 else -1.0
            vector[index] += sign
        return l2_normalize(vector)

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class VertexEmbeddingClient:
    """Vertex AI text embedding client. Imported lazily so tests stay offline."""

    def __init__(
        self,
        project_id: str,
        location: str,
        model: str = "text-embedding-004",
        dim: int = 768,
    ) -> None:
        self.project_id = project_id
        self.location = location
        self.model = model
        self.dim = dim
        self._model = None

    def _load(self) -> None:
        if self._model is not None:
            return
        try:
            import vertexai  # type: ignore[import-not-found]
            from vertexai.language_models import TextEmbeddingModel  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "Vertex embeddings require the optional extra: uv sync --extra vertex"
            ) from exc
        vertexai.init(project=self.project_id, location=self.location)
        self._model = TextEmbeddingModel.from_pretrained(self.model)

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self._load()
        embeddings = self._model.get_embeddings(texts)  # type: ignore[union-attr]
        vectors = [list(item.values) for item in embeddings]
        if vectors:
            self.dim = len(vectors[0])
        return vectors

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self.embed_documents([text])
        return vectors[0]


def build_embedding_client(settings: object) -> EmbeddingClient:
    use_mock = bool(getattr(settings, "use_mock_embeddings", True))
    dim = int(getattr(settings, "embedding_dim", 256))
    if use_mock:
        logger.info("Using local hashing embeddings", extra={"dim": dim})
        return HashingEmbedder(dim=dim)

    project_id = str(getattr(settings, "gcp_project_id", "") or "")
    if not project_id:
        raise RuntimeError("GCP_PROJECT_ID is required when USE_MOCK_EMBEDDINGS is false")
    return VertexEmbeddingClient(
        project_id=project_id,
        location=str(getattr(settings, "vertex_location", "us-central1")),
        model=str(getattr(settings, "vertex_embedding_model", "text-embedding-004")),
        dim=768,
    )


def embedding_norm(vector: list[float]) -> float:
    return math.sqrt(sum(value * value for value in vector))
