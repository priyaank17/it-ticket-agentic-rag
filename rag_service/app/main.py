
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
