
"""Evaluation skill connecting to Azure Prompt Flow."""

from __future__ import annotations

import json
import logging

import httpx
from semantic_kernel.functions.kernel_function_decorator import kernel_function

from ..config import get_settings
from ..models import Answer, EvaluationResult

logger = logging.getLogger(__name__)
settings = get_settings()


class EvaluationSkill:
    """Sends answers to Prompt Flow Evaluate and emits groundedness scores."""

    def _call_prompt_flow(self, question: str, answer: Answer) -> EvaluationResult:
        if not settings.prompt_flow_url or not settings.prompt_flow_key:
            raise RuntimeError("prompt flow not configured")
        payload = {
            "question": question,
            "answer": answer.text,
            "citations": answer.citations,
        }
        headers = {"Authorization": f"Bearer {settings.prompt_flow_key}"}
        response = httpx.post(settings.prompt_flow_url, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        return EvaluationResult(
            grounded=data.get("grounded", True),
            relevance=float(data.get("relevance", 0.9)),
            feedback=data.get("feedback"),
        )

    @kernel_function(
        name="evaluate_answer",
        description="Evaluate groundedness and relevance using Prompt Flow.",
    )
    async def evaluate_answer(self, question: str, answer_json: str) -> str:
        answer_payload = json.loads(answer_json or "{}")
        answer = Answer(text=answer_payload.get("answer", ""), citations=answer_payload.get("citations", []))
        try:
            evaluation = self._call_prompt_flow(question, answer)
        except Exception as exc:  # noqa: BLE001
            logger.warning("prompt flow evaluator unavailable (%s); using heuristic", exc)
            grounded = bool(answer.citations)
            relevance = 0.8 if grounded else 0.4
            evaluation = EvaluationResult(grounded=grounded, relevance=relevance, feedback="heuristic evaluation")
        return json.dumps(
            {
                "grounded": evaluation.grounded,
                "relevance": evaluation.relevance,
                "feedback": evaluation.feedback,
            }
        )
