"""Neo4j ingestion helpers."""

from __future__ import annotations

import logging
from itertools import islice
from typing import Dict, Iterable, List

from neo4j import GraphDatabase

from .config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))


def _batched(iterable: Iterable[Dict], size: int) -> Iterable[List[Dict]]:
    iterator = iter(iterable)
    while chunk := list(islice(iterator, size)):
        yield chunk


def _ingest_batch(tx, tickets: List[Dict]):  # noqa: ANN001
    for ticket in tickets:
        tx.run(
            """
            MERGE (t:Ticket {ticket_id:$ticket_id})
            SET t.summary = $summary,
                t.priority = $priority,
                t.status = $status,
                t.device = $device,
                t.driver_version = $driver_version,
                t.cuda_version = $cuda_version,
                t.error_signatures = $error_signatures,
                t.labels = $labels,
                t.components = $components,
                t.last_updated = $last_updated,
                t.created_at = $created_at
            """,
            **ticket,
        )

        for label in ticket.get("labels", []):
            tx.run(
                """
                MERGE (l:Label {name:$label})
                MERGE (t:Ticket {ticket_id:$ticket_id})-[:TAGGED_AS]->(l)
                """,
                label=label,
                ticket_id=ticket["ticket_id"],
            )

        for component in ticket.get("components", []):
            tx.run(
                """
                MERGE (c:Component {name:$component})
                MERGE (t:Ticket {ticket_id:$ticket_id})-[:RELATES_TO_COMPONENT]->(c)
                """,
                component=component,
                ticket_id=ticket["ticket_id"],
            )

        for error_signature in ticket.get("error_signatures", []):
            tx.run(
                """
                MERGE (e:ErrorSignature {name:$error_signature})
                MERGE (t:Ticket {ticket_id:$ticket_id})-[:HAS_ERROR]->(e)
                """,
                error_signature=error_signature,
                ticket_id=ticket["ticket_id"],
            )

        for relation, rel_type in [
            ("related_tickets", "RELATES_TO"),
            ("duplicates", "DUPLICATE_OF"),
            ("blocks", "BLOCKS"),
            ("blocked_by", "BLOCKED_BY"),
            ("dependencies", "DEPENDS_ON"),
        ]:
            for target in ticket.get(relation, []):
                tx.run(
                    f"""
                    MERGE (target:Ticket {{ticket_id:$target_id}})
                    MERGE (source:Ticket {{ticket_id:$ticket_id}})-[:{rel_type}]->(target)
                    """,
                    target_id=target,
                    ticket_id=ticket["ticket_id"],
                )

        for comment in ticket.get("comments", []):
            tx.run(
                """
                MERGE (c:Comment {comment_id:$comment_id})
                SET c.author = $author,
                    c.body = $comment,
                    c.timestamp = $timestamp
                MERGE (t:Ticket {ticket_id:$ticket_id})-[:HAS_COMMENT]->(c)
                """,
                ticket_id=ticket["ticket_id"],
                comment_id=comment["comment_id"],
                author=comment.get("author"),
                comment=comment.get("comment"),
                timestamp=comment.get("timestamp"),
            )


def ingest_graph(tickets: List[Dict], batch_size: int = 200) -> None:
    if not tickets:
        logger.warning("no tickets to ingest into graph")
        return
    with driver.session() as session:
        for chunk in _batched(tickets, batch_size):
            session.execute_write(_ingest_batch, chunk)
            logger.info("ingested %s tickets into Neo4j", len(chunk))
