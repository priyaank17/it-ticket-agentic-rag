import httpx
import json
import os
from mcp.server.fastmcp import FastMCP
from .config import settings

# OpenTelemetry Setup
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource

def setup_telemetry():
    resource = Resource.create({"service.name": "it-ticket-mcp-server"})
    provider = TracerProvider(resource=resource)
    
    # Use OTLP if configured, otherwise Console (for demo/debug)
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        exporter = OTLPSpanExporter()
    else:
        # Default to no-op or console if you want to see traces in stdout
        # keeping it silent by default to not clutter stdout for the agent
        return 

    processor = BatchSpanProcessor(exporter)
    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)

setup_telemetry()
tracer = trace.get_tracer(__name__)

mcp = FastMCP("IT Ticket Agent")

@mcp.tool()
async def search_tickets(query: str) -> str:
    """
    Search for IT tickets using hybrid retrieval (vector + keyword).
    
    Args:
        query: The search query describing the issue (e.g., "network outage in building 5").
    """
    url = f"{settings.RAG_SERVICE_URL}/retrieve"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json={"query": query})
            response.raise_for_status()
            results = response.json()
            # Format results for better readability
            formatted = []
            for r in results:
                formatted.append(f"Ticket ID: {r.get('ticket_id')}\nScore: {r.get('score')}\nContent: {r.get('content')}\n---")
            return "\n".join(formatted)
        except Exception as e:
            return f"Error searching tickets: {str(e)}"

@mcp.tool()
async def get_ticket_details(ticket_id: str) -> str:
    """
    Get detailed information for a specific ticket.
    
    Args:
        ticket_id: The ID of the ticket to fetch.
    """
    url = f"{settings.RAG_SERVICE_URL}/hydrate"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json={"ticket_ids": [ticket_id]})
            response.raise_for_status()
            results = response.json()
            if not results:
                return f"No details found for ticket {ticket_id}"
            
            # Since hydrate returns chunks, we might get multiple chunks for one ticket.
            # We'll concatenate them.
            content = "\n".join([r.get('content', '') for r in results])
            return f"Ticket {ticket_id} Details:\n{content}"
        except Exception as e:
            return f"Error fetching ticket details: {str(e)}"

@mcp.tool()
async def get_ticket_relationships(ticket_id: str) -> str:
    """
    Get related tickets and entities from the knowledge graph.
    
    Args:
        ticket_id: The ID of the ticket to explore.
    """
    url = f"{settings.GRAPH_SERVICE_URL}/graph/expand/{ticket_id}"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url)
            response.raise_for_status()
            data = response.json()
            return json.dumps(data, indent=2)
        except Exception as e:
            return f"Error fetching relationships: {str(e)}"

@mcp.tool()
async def submit_ticket_analysis(ticket_id: str, analysis: str) -> str:
    """
    Submit an analysis or insight for a specific ticket.
    
    Args:
        ticket_id: The ID of the ticket.
        analysis: The text of the analysis/insight.
    """
    # For now, we'll just log this to a file as we don't have a backend endpoint for it yet.
    entry = {"ticket_id": ticket_id, "analysis": analysis}
    try:
        with open("ticket_analysis_log.json", "a") as f:
            f.write(json.dumps(entry) + "\n")
        return "Analysis submitted successfully."
    except Exception as e:
        return f"Error submitting analysis: {str(e)}"

if __name__ == "__main__":
    mcp.run()
