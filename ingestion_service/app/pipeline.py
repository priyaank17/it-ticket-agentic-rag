"""End-to-end ingestion pipeline entrypoints."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict

from .chunker import chunk_collection
from .config import get_settings
from .graph_ingest import ingest_graph
from .indexer import create_index_if_not_exists, index_chunks
from .preprocess import preprocess_collection, summarize_dataset

logger = logging.getLogger(__name__)
settings = get_settings()


def _load_dataset(limit: int | None = None):
    dataset_path = Path(__file__).parent / settings.dataset_path
    with dataset_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if limit:
        data = data[:limit]
    return data


def run_full_ingestion(limit: int | None = None) -> Dict:
    effective_limit = 50 if limit is None else limit
    raw_tickets = _load_dataset(effective_limit)
    normalized = preprocess_collection(raw_tickets)
    ingest_graph(normalized)
    chunks = chunk_collection(normalized)
    create_index_if_not_exists()
    indexed = index_chunks(chunks)
    summary = summarize_dataset(normalized)
    summary["chunks_indexed"] = indexed
    logger.info("ingestion complete: %s", summary)
    return summary
