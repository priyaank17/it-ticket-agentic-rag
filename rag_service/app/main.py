
from __future__ import annotations

import logging
from typing import Any, Dict, List

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .orchestrator import run_rag

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="IT Ticket Hybrid Graph RAG")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,
)


class ChatRequest(BaseModel):
    query: str = Field(..., description="User question about IT tickets")


class ChatResponse(BaseModel):
    answer: str
    citations: List[str]
    plan: Dict[str, Any]
    evaluation: Dict[str, Any]


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest):
    return await run_rag(payload.query)


class RetrieveRequest(BaseModel):
    query: str
    filters: Dict[str, str] = {}
    top_k: int = 10
    vector_k: int = 10
    use_graph: bool = True
    graph_hops: int = 2
    rerank_top_k: int = 6
    include_logs: bool = True


@app.post("/retrieve")
async def retrieve(payload: RetrieveRequest):
    from .models import RetrievalPlan
    from .services import search
    from dataclasses import asdict

    plan = RetrievalPlan(
        query=payload.query,
        filters=payload.filters,
        top_k=payload.top_k,
        vector_k=payload.vector_k,
        use_graph=payload.use_graph,
        graph_hops=payload.graph_hops,
        rerank_top_k=payload.rerank_top_k,
        include_logs=payload.include_logs,
    )
    chunks = search.hybrid_search(plan)
    return [asdict(c) for c in chunks]


class HydrateRequest(BaseModel):
    ticket_ids: List[str]
    limit_per_ticket: int = 2


@app.post("/hydrate")
async def hydrate(payload: HydrateRequest):
    from .services import search
    from dataclasses import asdict

    chunks = search.fetch_chunks_for_ticket_ids(payload.ticket_ids, limit_per_ticket=payload.limit_per_ticket)
    return [asdict(c) for c in chunks]
