"""Cross-encoder reranker skill."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from typing import List

import httpx
from semantic_kernel.functions.kernel_function_decorator import kernel_function

from ..config import get_settings
from ..models import RetrievedChunk

logger = logging.getLogger(__name__)
settings = get_settings()


class RerankerSkill:
    """Calls an external Azure ML / custom endpoint to score documents."""

    def _call_external_reranker(self, query: str, chunks: List[RetrievedChunk]) -> List[float]:
        if not settings.reranker_endpoint or not settings.reranker_key:
            raise RuntimeError("reranker endpoint not configured")
        payload = {
            "query": query,
            "documents": [{"text": chunk.content, "metadata": chunk.metadata} for chunk in chunks],
        }
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {settings.reranker_key}"}
        response = httpx.post(settings.reranker_endpoint, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        return data.get("scores", [])

    @kernel_function(
        name="rerank_chunks",
        description="Rerank retrieved chunks using a cross-encoder scoring model.",
    )
    async def rerank_chunks(self, query: str, chunks_json: str, top_k: int = 6) -> str:
        chunk_dicts = json.loads(chunks_json or "[]")
        chunks = [RetrievedChunk(**chunk) for chunk in chunk_dicts]
        if not chunks:
            return json.dumps([])
        try:
            scores = self._call_external_reranker(query, chunks)
            scored = sorted(zip(chunks, scores, strict=False), key=lambda item: item[1], reverse=True)
            reranked = [chunk for chunk, _score in scored[:top_k]]
        except Exception as exc:  # noqa: BLE001
            logger.warning("reranker unavailable (%s); falling back to semantic score", exc)
            reranked = sorted(chunks, key=lambda chunk: chunk.score, reverse=True)[:top_k]
        return json.dumps([asdict(chunk) for chunk in reranked])

