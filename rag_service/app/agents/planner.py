
"""Semantic Kernel planner skill."""

from __future__ import annotations

import json
from dataclasses import asdict
from uuid import uuid4

from semantic_kernel.functions.kernel_function_decorator import kernel_function
from semantic_kernel.memory.semantic_text_memory_base import SemanticTextMemoryBase

import logging

from ..models import RetrievalPlan

logger = logging.getLogger(__name__)

DEVICE_KEYWORDS = ["a100", "h100", "t4", "l40"]


class PlannerSkill:
    """Transforms a user query into a RetrievalPlan and stores it in semantic memory."""

    def __init__(self, memory: SemanticTextMemoryBase | None = None) -> None:
        self.memory = memory

    @kernel_function(
        name="build_plan",
        description="Analyze the IT ticket question and decide which retrievers/filters to use.",
    )
    async def build_plan(self, query: str) -> str:
        normalized = query.lower()
        filters = {}
        for device in DEVICE_KEYWORDS:
            if device in normalized:
                filters["device"] = device.upper()
                break

        use_graph = any(keyword in normalized for keyword in ["similar", "related", "duplicate", "trend"])
        include_logs = any(keyword in normalized for keyword in ["log", "trace", "stack", "error"])

        plan = RetrievalPlan(
            query=query,
            filters=filters,
            use_graph=use_graph or not filters,
            include_logs=include_logs,
        )

        if self.memory:
            try:
                await self.memory.save_information(
                    collection="chat-history",
                    text=query,
                    id=str(uuid4()),
                    description="user-query",
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("semantic memory save skipped: %s", exc)

        return json.dumps(asdict(plan))
