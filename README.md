# IT Ticket Agentic RAG (MCP Edition)

A production-grade **Multi-Agent System** for IT ticket analytics, built with the **Model Context Protocol (MCP)**.

This system uses an autonomous agent to solve complex IT queries by dynamically using tools exposed via an MCP server. It integrates Hybrid RAG (Vector + Keyword) and Graph Knowledge (Neo4j) to provide grounded, accurate answers.

## 🏗️ Architecture

The system follows a modern **Agentic Architecture** where a central autonomous agent orchestrates tools to achieve goals.

```mermaid
flowchart TD
    subgraph Client["Agent Layer"]
        Agent[**Autonomous Agent**<br/>(Python Loop + LLM)]
    end

    subgraph Middleware["MCP Layer"]
        MCP[**MCP Server**<br/>(FastMCP)]
    end

    subgraph Backend["Microservices"]
        RAG[**RAG Service**<br/>(Hybrid Search)]
        Graph[**Graph Service**<br/>(Neo4j API)]
        Ingest[**Ingestion Service**<br/>(ETL Pipeline)]
    end

    subgraph Data["Data Layer"]
        Vector[(Azure AI Search)]
        Neo4j[(Neo4j Graph)]
    end

    Agent <-->|MCP Protocol| MCP
    MCP <-->|HTTP| RAG
    MCP <-->|HTTP| Graph
    RAG <--> Vector
    Graph <--> Neo4j
    Ingest --> Vector
    Ingest --> Neo4j
```

### Key Components
- **Agent (`agent/`)**: A true autonomous agent that plans and executes multi-step workflows. It uses Azure OpenAI to reason and select tools.
- **MCP Server (`mcp_server/`)**: Exposes backend capabilities as standard MCP tools:
    - `search_tickets`: Hybrid search (Semantic + Keyword).
    - `get_ticket_details`: Fetch full ticket content.
    - `get_ticket_relationships`: Explore graph connections (duplicates, blockers).
- **RAG Service (`rag_service/`)**: Provides the core retrieval logic and semantic ranking.
- **Graph Service (`graph_service/`)**: Interface for Neo4j graph traversals.

## 🚀 Quickstart

### Prerequisites
- Python 3.10+
- Docker (optional, for containerized run)
- Azure OpenAI & Azure AI Search credentials

### 1. Environment Setup
Copy `env.sample` to `.env` and fill in your Azure/Neo4j credentials.
```bash
cp env.sample .env
```

### 2. Install Dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate

# Install backend services
pip install -r ingestion_service/requirements.txt \
            -r rag_service/requirements.txt \
            -r graph_service/requirements.txt

# Install MCP components
pip install -e mcp_server
pip install -r agent/requirements.txt
```

### 3. Start Backend Services
Open two terminal tabs to run the microservices:
```bash
# Terminal 1: RAG Service
uvicorn rag_service.app.main:app --port 8000 --reload

# Terminal 2: Graph Service
uvicorn graph_service.app.main:app --port 8002 --reload
```

### 4. Run the Agent
In a new terminal, launch the autonomous agent:
```bash
python agent/main.py
```
**Example Interaction**:
> **You**: "Investigate the network outage in Building 5. Are there related tickets?"
> **Agent**: *Thinking...*
> 1. Calls `search_tickets("network outage Building 5")`
> 2. Analyzes results, finds Ticket #1023.
> 3. Calls `get_ticket_relationships("1023")`
> 4. Finds it blocks Ticket #1045.
> **Agent**: "I found Ticket #1023 regarding the switch failure in Building 5. It is currently blocking Ticket #1045 (WiFi AP deployment)..."

## 🛡️ Production Features

### Observability
The MCP Server is instrumented with **OpenTelemetry**.
- Set `OTEL_EXPORTER_OTLP_ENDPOINT` in `.env` to send traces to Jaeger/Zipkin/Aspire.
- Traces cover tool execution, latency, and errors.

### Testing
Comprehensive `pytest` suite for the MCP tools.
```bash
pytest tests/
```

### Docker Support
Build the MCP server container:
```bash
docker build -t it-ticket-mcp-server -f mcp_server/Dockerfile .
```

## 📂 Repository Structure
| Path | Description |
| --- | --- |
| `agent/` | Autonomous agent client (LLM loop). |
| `mcp_server/` | MCP Server exposing RAG/Graph tools. |
| `rag_service/` | Hybrid retrieval & ranking service. |
| `graph_service/` | Neo4j graph API. |
| `ingestion_service/` | ETL pipeline for ticket data. |
| `docs/` | Architecture diagrams and deep dives. |
| `tests/` | Unit and integration tests. |
