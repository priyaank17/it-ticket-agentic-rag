"""Embedding helper that prefers Azure OpenAI but has a deterministic fallback."""

from __future__ import annotations

import hashlib
import logging
from typing import Iterable, List

from openai import AzureOpenAI

from .config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_client: AzureOpenAI | None = None


def _get_client() -> AzureOpenAI | None:
    global _client
    if _client or not settings.azure_openai_endpoint or not settings.azure_openai_key:
        return _client
    _client = AzureOpenAI(
        api_version=settings.azure_openai_api_version,
        azure_endpoint=settings.azure_openai_endpoint,
        api_key=settings.azure_openai_key,
    )
    return _client


def _fallback_embedding(text: str) -> List[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    # Repeat digest to match embedding_dimensions.
    vector = []
    while len(vector) < settings.embedding_dimensions:
        vector.extend(int(b) / 255 for b in digest)
    return vector[: settings.embedding_dimensions]


def embed_texts(texts: Iterable[str]) -> List[List[float]]:
    client = _get_client()
    texts = list(texts)
    if not texts:
        return []
    if not client:
        logger.warning("Azure OpenAI credentials missing; falling back to deterministic embeddings.")
        return [_fallback_embedding(text) for text in texts]

    response = client.embeddings.create(
        model=settings.embedding_model,
        input=texts,
        dimensions=settings.embedding_dimensions,
    )
    return [record.embedding for record in response.data]
