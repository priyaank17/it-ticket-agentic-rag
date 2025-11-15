"""Utility helpers shared across ingestion modules."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Iterable, List, Sequence

HTML_TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
GPU_PATTERN = re.compile(r"\b(A100|H100|L40|T4|V100|P100|RTX\s?\d{3,4}|GTX\s?\d{3,4})\b", re.IGNORECASE)
DRIVER_PATTERN = re.compile(r"\b\d{3,4}\.\d{2}\.\d{2}\b")
CUDA_PATTERN = re.compile(r"(?:cuda(?:\s*version)?\s*[:=]?\s*)(\d+(?:\.\d+)?)", re.IGNORECASE)
ERROR_PATTERN = re.compile(r"(CUDA_ERROR_[A-Z_]+|Xid\s+\d+|illegal memory access)", re.IGNORECASE)


def clean_text(value: str | None) -> str:
    """Basic cleaning: strip HTML, normalize whitespace, keep ASCII."""
    if not value:
        return ""
    text = HTML_TAG_RE.sub(" ", str(value))
    text = text.replace("&nbsp;", " ")
    text = WHITESPACE_RE.sub(" ", text)
    return text.strip()


def split_sentences(text: str) -> List[str]:
    """Naive sentence splitter good enough for chunking."""
    # Split on punctuation, keep short fragments merged.
    raw = re.split(r"(?<=[.!?])\s+", text)
    sentences: List[str] = []
    buffer = []
    for fragment in raw:
        if not fragment:
            continue
        buffer.append(fragment)
        joined = " ".join(buffer).strip()
        if len(joined.split()) >= 40 or fragment.endswith((".", "!", "?")):
            sentences.append(joined)
            buffer = []
    if buffer:
        sentences.append(" ".join(buffer).strip())
    return sentences


def token_windows(tokens: Sequence[str], window: int, overlap: int) -> Iterable[List[str]]:
    """Yield sliding windows of tokens."""
    if not tokens:
        return []
    step = max(1, window - overlap)
    for start in range(0, len(tokens), step):
        yield list(tokens[start : start + window])


def extract_device_signals(text: str) -> dict:
    """Pull GPU, driver, CUDA hints out of free-form text."""
    signals: dict = {}
    if match := GPU_PATTERN.search(text):
        signals["device_hint"] = match.group(1).upper().replace(" ", "")
    if match := DRIVER_PATTERN.search(text):
        signals["driver_hint"] = match.group(0)
    if match := CUDA_PATTERN.search(text):
        signals["cuda_hint"] = match.group(1)
    return signals


def extract_error_signatures(text: str) -> List[str]:
    """Return unique error signatures that we care about."""
    matches = {m.group(1).upper().replace(" ", "_") for m in ERROR_PATTERN.finditer(text)}
    return sorted(matches)


def normalize_label(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"[^a-z0-9_]+", "-", value.strip().lower())
    return cleaned or None


def parse_timestamp(value: str | None) -> str | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.isoformat()

