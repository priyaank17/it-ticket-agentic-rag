"""Datamodels shared across agents."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class RetrievalPlan:
    query: str
    filters: Dict[str, str]
    top_k: int = 10
    vector_k: int = 10
    use_graph: bool = True
    graph_hops: int = 2
    rerank_top_k: int = 6
    include_logs: bool = True


@dataclass
class RetrievedChunk:
    chunk_id: str
    ticket_id: str
    content: str
    chunk_type: str
    score: float
    metadata: Dict


@dataclass
class Answer:
    text: str
    citations: List[str]
    reasoning: Optional[str] = None


@dataclass
class EvaluationResult:
    grounded: bool
    relevance: float
    feedback: Optional[str] = None
