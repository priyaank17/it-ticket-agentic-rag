
from neo4j import GraphDatabase

from .config import get_settings

settings = get_settings()
driver = GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))


def fetch_related(ticket_id, hops=2):
    q = """
    MATCH (t:Ticket {ticket_id:$id})
    MATCH (t)-[:DUPLICATE_OF|RELATES_TO|BLOCKS|BLOCKED_BY|DEPENDS_ON*1..$hops]->(x:Ticket)
    RETURN DISTINCT x.ticket_id AS tid
    LIMIT 50
    """
    with driver.session() as s:
        return [r["tid"] for r in s.run(q, id=ticket_id, hops=hops)]
