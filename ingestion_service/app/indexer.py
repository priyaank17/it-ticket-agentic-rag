"""Azure AI Search indexing helpers."""

from __future__ import annotations

import logging
from typing import Iterable, List

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SearchableField,
    SemanticConfiguration,
    SemanticField,
    SemanticSearch,
    SimpleField,
    VectorSearch,
    VectorSearchAlgorithmConfiguration,
    VectorSearchProfile,
)

from .config import get_settings
from .embed import embed_texts

logger = logging.getLogger(__name__)
settings = get_settings()


def _index_client() -> SearchIndexClient:
    return SearchIndexClient(endpoint=settings.search_endpoint, credential=AzureKeyCredential(settings.search_key))


def _doc_client() -> SearchClient:
    return SearchClient(
        endpoint=settings.search_endpoint,
        index_name=settings.search_index_name,
        credential=AzureKeyCredential(settings.search_key),
    )


def create_index_if_not_exists() -> None:
    client = _index_client()
    existing = {idx.name for idx in client.list_indexes()}
    if settings.search_index_name in existing:
        logger.info("search index '%s' already exists", settings.search_index_name)
        return

    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SearchableField(name="content", type=SearchFieldDataType.String, analyzer_name="en.lucene"),
        SimpleField(name="ticket_id", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="chunk_type", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SimpleField(name="chunk_index", type=SearchFieldDataType.Int32, filterable=True, sortable=True),
        SearchableField(name="priority", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="status", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="device", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="driver_version", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="cuda_version", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="derived_device", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="derived_driver", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchableField(name="derived_cuda", type=SearchFieldDataType.String, filterable=True, facetable=True),
        SearchField(
            name="labels",
            type=SearchFieldDataType.Collection(SearchFieldDataType.String),
            filterable=True,
            facetable=True,
        ),
        SearchField(
            name="components",
            type=SearchFieldDataType.Collection(SearchFieldDataType.String),
            filterable=True,
            facetable=True,
        ),
        SearchField(
            name="error_signatures",
            type=SearchFieldDataType.Collection(SearchFieldDataType.String),
            filterable=True,
        ),
        SearchableField(name="metadata_json", type=SearchFieldDataType.String),
        SearchField(
            name="vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            vector_search_dimensions=settings.embedding_dimensions,
            vector_search_profile_name="it-ticket-profile",
        ),
    ]

    # Use plain dicts for vector search configuration so the JSON sent to the service
    # includes the exact field names the service expects (e.g. "kind" and "algorithmConfigurationName").
    vector_search = {
        "algorithms": [
            {
                "name": "it-ticket-hnsw",
                "kind": "hnsw",
                "parameters": {"m": 4, "efConstruction": 400},
            }
        ],
        "profiles": [
            {
                "name": "it-ticket-profile",
                "algorithm": "it-ticket-hnsw",
            }
        ],
    }

    semantic_search = SemanticSearch(
        configurations=[
            SemanticConfiguration(
                name="it-ticket-semantic",
                prioritized_fields={
                    "title_field": SemanticField(field_name="ticket_id"),
                    "content_fields": [
                        SemanticField(field_name="content"),
                        SemanticField(field_name="metadata_json"),
                    ],
                },
            )
        ]
    )

    index = SearchIndex(
        name=settings.search_index_name,
        fields=fields,
        vector_search=vector_search,
        semantic_settings=semantic_search,
    )
    client.create_index(index)
    logger.info("created Azure AI Search index '%s'", settings.search_index_name)


def index_chunks(chunks: Iterable[dict], batch_size: int = 500) -> int:
    chunks = list(chunks)
    if not chunks:
        return 0
    vectors = embed_texts([chunk["content"] for chunk in chunks])
    documents: List[dict] = []
    for chunk, vector in zip(chunks, vectors, strict=False):
        documents.append({"@search.action": "upload", **chunk, "vector": vector})

    client = _doc_client()
    for start in range(0, len(documents), batch_size):
        batch = documents[start : start + batch_size]
        client.upload_documents(batch)
        logger.info("uploaded %s documents to Azure AI Search", len(batch))
    return len(documents)
