
"""Graph expansion skill backed by Neo4j."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from typing import List

from neo4j import GraphDatabase
from semantic_kernel.functions.kernel_function_decorator import kernel_function

from ..config import get_settings
from ..models import RetrievedChunk
from ..services import search

logger = logging.getLogger(__name__)
settings = get_settings()
driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))


def _chunk_payload(chunk: RetrievedChunk) -> dict:
    payload = asdict(chunk)
    payload["metadata"] = payload.get("metadata") or {}
    return payload


class GraphSkill:
    """Expands tickets via Neo4j and hydrates additional context from Azure AI Search."""

    @kernel_function(
        name="expand_related",
        description="Expand similar/duplicate/blocked tickets using the graph and return hydrated chunks.",
    )
    async def expand_related(self, seed_ticket_ids: str, hops: int = 2) -> str:
        ids = list({tid for tid in json.loads(seed_ticket_ids or "[]") if tid})
        if not ids:
            return json.dumps({"ticket_ids": [], "chunks": []})

        query = """
        MATCH (seed:Ticket)
        WHERE seed.ticket_id IN $seed_ids
        MATCH (seed)-[:DUPLICATE_OF|RELATES_TO|BLOCKS|BLOCKED_BY|DEPENDS_ON*1..$hops]->(related:Ticket)
        RETURN DISTINCT related.ticket_id AS ticket_id
        LIMIT 50
        """
        try:
            with driver.session() as session:
                records = session.run(query, seed_ids=ids, hops=min(hops, settings.graph_max_hops))
                related_ids = [record["ticket_id"] for record in records]
        except Exception as exc:  # noqa: BLE001
            logger.warning("graph lookup failed: %s", exc)
            related_ids = []

        chunks: List[RetrievedChunk] = []
        if related_ids:
            chunks = search.fetch_chunks_for_ticket_ids(related_ids)

        return json.dumps({"ticket_ids": related_ids, "chunks": [_chunk_payload(c) for c in chunks]})
