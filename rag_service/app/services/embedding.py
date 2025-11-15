"""Embedding helper for the chat service."""

from __future__ import annotations

import hashlib
import logging
from typing import Iterable, List

from openai import AzureOpenAI

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
_client: AzureOpenAI | None = None


def _get_client() -> AzureOpenAI:
    global _client
    if _client is None:
        _client = AzureOpenAI(
            api_version=settings.azure_openai_api_version,
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_key,
        )
    return _client


def _fallback_embedding(text: str) -> List[float]:
    digest = hashlib.sha1(text.encode("utf-8")).digest()
    vector = []
    while len(vector) < settings.embedding_dimensions:
        vector.extend(int(b) / 255 for b in digest)
    return vector[: settings.embedding_dimensions]


def embed_query(text: str) -> List[float]:
    if not text:
        return _fallback_embedding("empty")
    try:
        client = _get_client()
        resp = client.embeddings.create(
            model=settings.embedding_model,
            input=[text],
            dimensions=settings.embedding_dimensions,
        )
        return resp.data[0].embedding
    except Exception as exc:  # noqa: BLE001
        logger.warning("embedding fallback: %s", exc)
        return _fallback_embedding(text)

