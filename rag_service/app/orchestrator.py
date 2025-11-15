
"""Top-level orchestration that wires Semantic Kernel skills together."""

from __future__ import annotations

import json
import logging
from uuid import uuid4

from semantic_kernel.functions.function_result import FunctionResult

from .agents.answer_agent import AnswerSkill
from .agents.evaluator import EvaluationSkill
from .agents.graph_agent import GraphSkill
from .agents.planner import PlannerSkill
from .agents.reranker import RerankerSkill
from .agents.retriever import RetrievalSkill
from .sk_kernel import build_kernel

logger = logging.getLogger(__name__)

kernel, services = build_kernel()
kernel.add_plugin(PlannerSkill(memory=services["memory"]), plugin_name="planner")
kernel.add_plugin(RetrievalSkill(), plugin_name="retrieval")
kernel.add_plugin(GraphSkill(), plugin_name="graph")
kernel.add_plugin(RerankerSkill(), plugin_name="reranker")
kernel.add_plugin(AnswerSkill(chat_service=services["chat"]), plugin_name="answer")
kernel.add_plugin(EvaluationSkill(), plugin_name="evaluation")


def _value(result: FunctionResult | None, default: str = "") -> str:
    if result is None or result.value is None:
        return default
    return str(result.value)


def _loads(value: str, fallback):
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


async def _run_pipeline(query: str) -> dict:
    plan_result = await kernel.invoke(plugin_name="planner", function_name="build_plan", query=query)
    plan_json = _value(plan_result, "{}")
    plan = _loads(plan_json, {})

    retrieval_result = await kernel.invoke(
        plugin_name="retrieval",
        function_name="hybrid_retrieve",
        plan_json=plan_json,
    )
    retrieved_chunks = _loads(_value(retrieval_result, "[]"), [])
    ticket_ids = sorted({chunk.get("ticket_id") for chunk in retrieved_chunks if chunk.get("ticket_id")})

    if plan.get("use_graph"):
        graph_result = await kernel.invoke(
            plugin_name="graph",
            function_name="expand_related",
            seed_ticket_ids=json.dumps(ticket_ids),
            hops=plan.get("graph_hops", 2),
        )
        graph_payload = _loads(_value(graph_result, "{}"), {})
        graph_ids = graph_payload.get("ticket_ids") or []
        ticket_ids = sorted({*ticket_ids, *graph_ids})
        retrieved_chunks.extend(graph_payload.get("chunks") or [])

    rerank_result = await kernel.invoke(
        plugin_name="reranker",
        function_name="rerank_chunks",
        query=query,
        chunks_json=json.dumps(retrieved_chunks),
        top_k=plan.get("rerank_top_k", 6),
    )
    ranked_chunks = _loads(_value(rerank_result, "[]"), [])

    answer_result = await kernel.invoke(
        plugin_name="answer",
        function_name="compose_answer",
        question=query,
        chunks_json=json.dumps(ranked_chunks),
    )
    answer_payload = _loads(_value(answer_result, "{}"), {})

    evaluation_result = await kernel.invoke(
        plugin_name="evaluation",
        function_name="evaluate_answer",
        question=query,
        answer_json=json.dumps(answer_payload),
    )
    evaluation_payload = _loads(_value(evaluation_result, "{}"), {})

    # Persist answer snapshot into semantic memory for future recall.
    memory = services["memory"]
    if hasattr(memory, "save_information"):
        await memory.save_information(
            collection="chat-history",
            text=answer_payload.get("answer", ""),
            id=str(uuid4()),
            description="assistant-answer",
        )

    logger.info(
        "completed Semantic Kernel run query='%s' citations=%s grounded=%s",
        query,
        answer_payload.get("citations"),
        evaluation_payload.get("grounded"),
    )

    return {
        "answer": answer_payload.get("answer", ""),
        "citations": answer_payload.get("citations", []),
        "plan": plan,
        "evaluation": evaluation_payload,
    }


async def run_rag(query: str) -> dict:
    return await _run_pipeline(query)
