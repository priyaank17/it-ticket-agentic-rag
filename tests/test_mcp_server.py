import pytest
import respx
from httpx import Response
from mcp_server.app import search_tickets, get_ticket_details, get_ticket_relationships

@pytest.mark.asyncio
async def test_search_tickets():
    async with respx.mock:
        respx.post("http://localhost:8000/retrieve").mock(return_value=Response(200, json=[
            {"ticket_id": "123", "score": 0.9, "content": "Issue with wifi"}
        ]))
        
        result = await search_tickets("wifi")
        assert "Ticket ID: 123" in result
        assert "Issue with wifi" in result

@pytest.mark.asyncio
async def test_get_ticket_details():
    async with respx.mock:
        respx.post("http://localhost:8000/hydrate").mock(return_value=Response(200, json=[
            {"content": "Full details of ticket 123"}
        ]))
        
        result = await get_ticket_details("123")
        assert "Ticket 123 Details:" in result
        assert "Full details of ticket 123" in result

@pytest.mark.asyncio
async def test_get_ticket_relationships():
    async with respx.mock:
        respx.get("http://localhost:8002/graph/expand/123").mock(return_value=Response(200, json={
            "related": ["456", "789"]
        }))
        
        result = await get_ticket_relationships("123")
        assert "related" in result
        assert "456" in result
