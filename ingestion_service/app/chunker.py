"""Chunking logic tailored for IT ticket data."""

from __future__ import annotations

import json
import uuid
from typing import Dict, List

from .config import get_settings
from .text_utils import clean_text, extract_device_signals, token_windows

settings = get_settings()


def _base_metadata(ticket: Dict, chunk_type: str, chunk_index: int) -> Dict:
    derived = extract_device_signals(ticket.get("description", ""))
    metadata = {
        "ticket_id": ticket["ticket_id"],
        "chunk_type": chunk_type,
        "chunk_index": chunk_index,
        "priority": ticket.get("priority"),
        "status": ticket.get("status"),
        "device": ticket.get("device"),
        "driver_version": ticket.get("driver_version"),
        "cuda_version": ticket.get("cuda_version"),
        "labels": ticket.get("labels", []),
        "components": ticket.get("components", []),
        "error_signatures": ticket.get("error_signatures", []),
        "derived_device": derived.get("device_hint"),
        "derived_driver": derived.get("driver_hint"),
        "derived_cuda": derived.get("cuda_hint"),
    }
    metadata["metadata_json"] = json.dumps(metadata, default=str)
    return metadata


def _create_chunk(ticket: Dict, content: str, chunk_type: str, ordinal: int) -> Dict:
    return {
        "id": str(uuid.uuid4()),
        "content": content,
        **_base_metadata(ticket, chunk_type, ordinal),
    }


def _chunk_description(ticket: Dict) -> List[Dict]:
    description = ticket.get("description")
    if not description:
        return []
    chunks = []
    ordinal = 0
    tokens = description.split()
    for window in token_windows(tokens, settings.default_chunk_window, settings.default_chunk_overlap):
        chunk_text = " ".join(window).strip()
        if not chunk_text:
            continue
        chunks.append(_create_chunk(ticket, chunk_text, "description", ordinal))
        ordinal += 1
    return chunks


def _chunk_logs(ticket: Dict) -> List[Dict]:
    result = []
    ordinal = 0
    for log_entry in ticket.get("logs", []):
        lines = [line for line in log_entry.splitlines() if line.strip()]
        if not lines:
            continue
        chunk_size = 60
        for start in range(0, len(lines), chunk_size):
            snippet = "\n".join(lines[start : start + chunk_size]).strip()
            if snippet:
                result.append(_create_chunk(ticket, snippet, "log", ordinal))
                ordinal += 1
    return result


def _chunk_comments(ticket: Dict) -> List[Dict]:
    chunks = []
    for idx, comment in enumerate(ticket.get("comments", [])):
        body = clean_text(comment.get("comment"))
        if not body:
            continue
        prefix = f"{comment.get('author','unknown')} ({comment.get('timestamp','n/a')}): "
        chunks.append(_create_chunk(ticket, prefix + body, "comment", idx))
    return chunks


def _chunk_ocr(ticket: Dict) -> List[Dict]:
    chunks = []
    for idx, attachment in enumerate(ticket.get("attachments", [])):
        text = clean_text(attachment.get("ocr_text"))
        if text:
            label = f"{attachment.get('filename','attachment')} OCR:"
            chunks.append(_create_chunk(ticket, f"{label}\n{text}", "ocr", idx))
    return chunks


def chunk_ticket(ticket: Dict) -> List[Dict]:
    """Chunk a normalized ticket into semantic units + metadata."""
    chunks: List[Dict] = []
    if ticket.get("summary"):
        chunks.append(_create_chunk(ticket, ticket["summary"], "summary", 0))
    chunks.extend(_chunk_description(ticket))
    chunks.extend(_chunk_logs(ticket))
    chunks.extend(_chunk_comments(ticket))
    chunks.extend(_chunk_ocr(ticket))
    return chunks


def chunk_collection(tickets: List[Dict]) -> List[Dict]:
    out: List[Dict] = []
    for ticket in tickets:
        out.extend(chunk_ticket(ticket))
    return out
