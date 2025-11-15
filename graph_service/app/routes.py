
from fastapi import APIRouter
from .neo4j_client import fetch_related

router=APIRouter()

@router.get("/expand/{ticket_id}")
def expand(ticket_id:str, hops:int=2):
    return {"related": fetch_related(ticket_id, hops)}
