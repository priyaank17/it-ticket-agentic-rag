from __future__ import annotations

import logging

from fastapi import FastAPI
from pydantic import BaseModel

from .pipeline import run_full_ingestion

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="IT Ticket Ingestion Service")


class IngestionRequest(BaseModel):
    limit: int | None = None


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.post("/ingest")
def ingest(payload: IngestionRequest):
    summary = run_full_ingestion(limit=payload.limit)
    return {"status": "ok", **summary}
