"""Wrapper around Azure AI Search hybrid queries."""

from __future__ import annotations

import json
import logging
from typing import Dict, Iterable, List, Optional

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import QueryType, VectorizedQuery

from ..config import get_settings
from ..models import RetrievedChunk, RetrievalPlan
from .embedding import embed_query

logger = logging.getLogger(__name__)
settings = get_settings()

client = SearchClient(
    endpoint=settings.search_endpoint,
    index_name=settings.search_index_name,
    credential=AzureKeyCredential(settings.search_key),
)

SELECT_FIELDS = [
    "id",
    "ticket_id",
    "content",
    "chunk_type",
    "priority",
    "status",
    "device",
    "driver_version",
    "cuda_version",
    "labels",
    "components",
    "error_signatures",
    "metadata_json",
]


def _build_filter(filters: Dict[str, str]) -> Optional[str]:
    expressions = []
    for field, value in filters.items():
        if field and value:
            expressions.append(f"{field} eq '{value}'")
    if not expressions:
        return None
    return " and ".join(expressions)


def _deserialize_metadata(raw: Dict) -> Dict:
    metadata = raw.get("metadata_json")
    if isinstance(metadata, str):
        try:
            return json.loads(metadata)
        except json.JSONDecodeError:
            return {}
    return {}


def hybrid_search(plan: RetrievalPlan) -> List[RetrievedChunk]:
    vector = embed_query(plan.query)
    vector_query = VectorizedQuery(
        vector=vector,
        fields="vector",
        k=plan.vector_k,
    )
    filter_expr = _build_filter(plan.filters)

    results = client.search(
        search_text=plan.query,
        query_type=QueryType.SEMANTIC,
        semantic_configuration_name="it-ticket-semantic",
        vector_queries=[vector_query],
        top=plan.top_k,
        filter=filter_expr,
        select=SELECT_FIELDS,
    )
    chunks: List[RetrievedChunk] = []
    for doc in results:
        metadata = _deserialize_metadata(doc)
        chunks.append(
            RetrievedChunk(
                chunk_id=doc["id"],
                ticket_id=doc["ticket_id"],
                content=doc["content"],
                chunk_type=doc.get("chunk_type", "description"),
                score=doc["@search.score"],
                metadata={
                    "priority": doc.get("priority"),
                    "status": doc.get("status"),
                    "device": doc.get("device"),
                    "driver_version": doc.get("driver_version"),
                    "cuda_version": doc.get("cuda_version"),
                    "labels": doc.get("labels"),
                    "components": doc.get("components"),
                    "error_signatures": doc.get("error_signatures"),
                    **metadata,
                },
            )
        )
    return chunks


def fetch_chunks_for_ticket_ids(ticket_ids: Iterable[str], limit_per_ticket: int = 2) -> List[RetrievedChunk]:
    ids = list({tid for tid in ticket_ids if tid})
    if not ids:
        return []

    filter_expr = " or ".join(f"ticket_id eq '{tid}'" for tid in ids)
    results = client.search(
        search_text="*",
        filter=filter_expr,
        top=len(ids) * limit_per_ticket,
        select=SELECT_FIELDS,
    )
    return [
        RetrievedChunk(
            chunk_id=doc["id"],
            ticket_id=doc["ticket_id"],
            content=doc["content"],
            chunk_type=doc.get("chunk_type", "description"),
            score=doc.get("@search.score", 0.1),
            metadata=_deserialize_metadata(doc),
        )
        for doc in results
    ]
