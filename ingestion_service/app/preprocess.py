"""Ticket level preprocessing before chunking/indexing."""

from __future__ import annotations

import itertools
import logging
from typing import Dict, List

from .text_utils import (
    clean_text,
    extract_device_signals,
    extract_error_signatures,
    normalize_label,
    parse_timestamp,
)

logger = logging.getLogger(__name__)


def _ensure_list(values, *, flatten=False) -> List:
    if not values:
        return []
    if isinstance(values, str):
        return [values]
    if flatten:
        result = []
        for item in values:
            if isinstance(item, list):
                result.extend(item)
            else:
                result.append(item)
        return result
    return list(values)


def normalize_ticket(raw: Dict) -> Dict:
    """Normalize field names, clean text, enrich metadata."""
    ticket_id = str(raw.get("ticket_id") or raw.get("id"))
    if not ticket_id:
        raise ValueError("ticket_id is required")

    summary = clean_text(raw.get("summary") or raw.get("title"))
    description = clean_text(raw.get("description"))

    logs = [clean_text(log) for log in _ensure_list(raw.get("logs"), flatten=True) if clean_text(log)]
    comments = []
    for idx, comment in enumerate(_ensure_list(raw.get("comments"))):
        if not isinstance(comment, dict):
            body = clean_text(comment)
            if not body:
                continue
            comment = {"comment": body}
        normalized = {
            "comment_id": comment.get("comment_id") or f"{ticket_id}-c{idx}",
            "author": comment.get("author") or "unknown",
            "timestamp": parse_timestamp(comment.get("timestamp")) or comment.get("timestamp") or f"index:{idx}",
            "comment": clean_text(comment.get("comment")),
        }
        if normalized["comment"]:
            comments.append(normalized)
    comments.sort(key=lambda x: x["timestamp"])

    attachments = []
    for idx, attachment in enumerate(_ensure_list(raw.get("attachments"))):
        if not isinstance(attachment, dict):
            continue
        record = {
            "attachment_id": attachment.get("attachment_id") or f"{ticket_id}-a{idx}",
            "filename": attachment.get("filename"),
            "ocr_text": clean_text(attachment.get("ocr_text")),
        }
        attachments.append(record)

    labels = sorted(
        {label for label in (normalize_label(l) for l in _ensure_list(raw.get("labels"))) if label}
    )
    components = sorted(
        {label for label in (normalize_label(c) for c in _ensure_list(raw.get("components"))) if label}
    )

    combined_text = " ".join(filter(None, [summary, description, *logs]))
    signals = extract_device_signals(combined_text)

    error_signatures = sorted(
        {
            sig
            for sig in itertools.chain(
                extract_error_signatures(description),
                *(extract_error_signatures(log) for log in logs),
            )
        }
    )

    normalized = {
        "ticket_id": ticket_id,
        "summary": summary,
        "description": description,
        "priority": raw.get("priority") or "P3",
        "status": raw.get("status") or "Open",
        "device": raw.get("device") or signals.get("device_hint"),
        "driver_version": raw.get("driver_version") or signals.get("driver_hint"),
        "cuda_version": raw.get("cuda_version") or signals.get("cuda_hint"),
        "labels": labels,
        "components": components,
        "logs": logs,
        "comments": comments,
        "attachments": attachments,
        "related_tickets": _ensure_list(raw.get("related_tickets")),
        "duplicates": _ensure_list(raw.get("duplicates")),
        "blocks": _ensure_list(raw.get("blocks")),
        "blocked_by": _ensure_list(raw.get("blocked_by")),
        "dependencies": _ensure_list(raw.get("dependencies")),
        "error_signatures": error_signatures,
        "last_updated": parse_timestamp(raw.get("last_updated")),
        "created_at": parse_timestamp(raw.get("created_at")),
    }
    return normalized


def preprocess_collection(tickets: List[Dict]) -> List[Dict]:
    cleaned = []
    for idx, ticket in enumerate(tickets):
        try:
            cleaned.append(normalize_ticket(ticket))
        except Exception as exc:  # noqa: BLE001
            logger.warning("skipping ticket without id index=%s reason=%s", idx, exc)
    logger.info("normalized %s tickets", len(cleaned))
    return cleaned


def summarize_dataset(tickets: List[Dict]) -> Dict:
    priorities = {}
    devices = {}
    for ticket in tickets:
        priorities[ticket["priority"]] = priorities.get(ticket["priority"], 0) + 1
        if ticket.get("device"):
            devices[ticket["device"]] = devices.get(ticket["device"], 0) + 1
    return {
        "tickets": len(tickets),
        "priority_histogram": priorities,
        "device_histogram": devices,
    }
