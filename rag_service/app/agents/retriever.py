
"""Hybrid retrieval skill exposed to Semantic Kernel."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import List

from semantic_kernel.functions.kernel_function_decorator import kernel_function

from ..models import RetrievedChunk, RetrievalPlan
from ..services import search


def _chunk_payload(chunk: RetrievedChunk) -> dict:
    payload = asdict(chunk)
    # metadata may contain non-serializable keys (set); ensure JSON safe.
    payload["metadata"] = payload.get("metadata") or {}
    return payload


class RetrievalSkill:
    """Runs Azure AI Search hybrid retrieval with vector + semantic ranking."""

    @kernel_function(
        name="hybrid_retrieve",
        description="Retrieve relevant ticket chunks from Azure AI Search using the retrieval plan.",
    )
    async def hybrid_retrieve(self, plan_json: str) -> str:
        plan_dict = json.loads(plan_json or "{}")
        plan = RetrievalPlan(**plan_dict)
        chunks = search.hybrid_search(plan)
        return json.dumps([_chunk_payload(chunk) for chunk in chunks])

    @kernel_function(
        name="hydrate_ticket_chunks",
        description="Fetch representative chunks for a list of ticket IDs.",
    )
    async def hydrate_ticket_chunks(self, ticket_ids_json: str, limit_per_ticket: int = 2) -> str:
        ticket_ids = json.loads(ticket_ids_json or "[]")
        chunks = search.fetch_chunks_for_ticket_ids(ticket_ids, limit_per_ticket=limit_per_ticket)
        return json.dumps([_chunk_payload(chunk) for chunk in chunks])
