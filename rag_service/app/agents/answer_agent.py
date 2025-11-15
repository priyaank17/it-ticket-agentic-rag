
"""Answer generation skill backed by Semantic Kernel chat connector."""

from __future__ import annotations

import json
import logging
from textwrap import shorten
from typing import List

from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
from semantic_kernel.connectors.ai.open_ai.prompt_execution_settings.azure_chat_prompt_execution_settings import (
    AzureChatPromptExecutionSettings,
)
from semantic_kernel.contents.chat_history import ChatHistory
from semantic_kernel.functions.kernel_function_decorator import kernel_function

from ..models import Answer, RetrievedChunk

logger = logging.getLogger(__name__)


def _format_context(chunks: List[RetrievedChunk]) -> str:
    lines = []
    for chunk in chunks:
        trimmed = shorten(chunk.content.replace("\n", " "), width=800, placeholder=" ...")
        lines.append(f"[{chunk.ticket_id}::{chunk.chunk_type}] {trimmed}")
    return "\n".join(lines)


class AnswerSkill:
    """Uses the AzureChatCompletion connector registered with Semantic Kernel."""

    def __init__(self, chat_service: AzureChatCompletion) -> None:
        self.chat_service = chat_service

    @kernel_function(
        name="compose_answer",
        description="Generate a grounded response from curated ticket chunks.",
    )
    async def compose_answer(self, question: str, chunks_json: str) -> str:
        chunk_dicts = json.loads(chunks_json or "[]")
        chunks = [RetrievedChunk(**chunk) for chunk in chunk_dicts]
        citations = sorted({chunk.ticket_id for chunk in chunks})
        context = _format_context(chunks[:12])

        system_prompt = (
            "You are ITAssist, a reliability engineer focused on IT ticket analytics. "
            "Answer with grounded, verifiable insights using only the provided chunks. "
            "List remediation steps and cite ticket IDs inline."
        )
        user_prompt = f"Question:\n{question}\n\nContext:\n{context}\n\nRespond with markdown."

        try:
            chat_history = ChatHistory()
            chat_history.add_system_message(system_prompt)
            chat_history.add_user_message(user_prompt)
            settings = AzureChatPromptExecutionSettings(temperature=0.1)
            response = await self.chat_service.get_chat_message_content(chat_history, settings)
            answer_text = response.content if response else context
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM answer failed (%s); using extractive fallback", exc)
            answer_text = "\n".join(context.splitlines()[:5])

        payload = Answer(text=answer_text, citations=citations)
        return json.dumps({"answer": payload.text, "citations": payload.citations})
