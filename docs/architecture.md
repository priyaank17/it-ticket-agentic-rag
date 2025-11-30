# System Architecture

The IT Ticket Agentic RAG system is designed as a **Multi-Agent System** powered by the **Model Context Protocol (MCP)**. It decouples the "Brain" (Agent) from the "Tools" (MCP Server), allowing for greater flexibility, scalability, and autonomous behavior.

## High-Level Design

```mermaid
flowchart TD
    User([User]) <--> Agent
    
    subgraph "Agentic Layer"
        Agent[**Autonomous Agent**]
        Memory[(Session Memory)]
        Agent <--> Memory
    end

    subgraph "MCP Interface"
        MCP[**MCP Server**]
        Tools[**Tools**]
        MCP --> Tools
        Tools --> T1[search_tickets]
        Tools --> T2[get_ticket_details]
        Tools --> T3[get_ticket_relationships]
    end

    subgraph "Service Layer"
        RAG[**RAG Service**]
        Graph[**Graph Service**]
    end

    subgraph "Data Layer"
        AISearch[(Azure AI Search)]
        Neo4j[(Neo4j Graph)]
    end

    Agent <-->|MCP Protocol| MCP
    T1 -->|HTTP /retrieve| RAG
    T2 -->|HTTP /hydrate| RAG
    T3 -->|HTTP /expand| Graph
    RAG <--> AISearch
    Graph <--> Neo4j
```

## Components

### 1. Autonomous Agent (`agent/`)
The entry point for the user. It is a Python application running an LLM loop (Azure OpenAI).
- **Responsibility**: Understand user intent, plan steps, execute tools via MCP, and synthesize answers.
- **State**: Maintains conversation history in memory.
- **Protocol**: Connects to the MCP Server using `stdio` transport (spawns the server process).

### 2. MCP Server (`mcp_server/`)
The bridge between the Agent and the backend services. It implements the Model Context Protocol.
- **Tools**:
    - `search_tickets`: Performs hybrid search (Vector + Keyword) to find relevant tickets.
    - `get_ticket_details`: Retrieves full text and metadata for specific tickets.
    - `get_ticket_relationships`: Queries the Knowledge Graph for linked entities (e.g., "Ticket A blocks Ticket B").
- **Observability**: Emits OpenTelemetry traces for every tool call.

### 3. RAG Service (`rag_service/`)
The retrieval engine.
- **Hybrid Search**: Combines Azure AI Search vector results with keyword BM25 scores.
- **Reranking**: (Optional) Uses semantic rerankers to improve precision.
- **Endpoints**:
    - `/retrieve`: Search interface used by `search_tickets`.
    - `/hydrate`: Content fetcher used by `get_ticket_details`.

### 4. Graph Service (`graph_service/`)
The knowledge graph interface.
- **Neo4j**: Stores tickets as nodes and relationships (BLOCKS, DUPLICATE_OF, RELATES_TO).
- **Traversal**: Finds connected tickets up to $N$ hops away.

### 5. Ingestion Service (`ingestion_service/`)
The ETL pipeline (Offline).
- **Process**:
    1. Reads raw ticket JSON.
    2. Chunks text (Description, Logs, Comments).
    3. Generates Embeddings (Azure OpenAI).
    4. Indexes to Azure AI Search.
    5. Creates Graph relationships in Neo4j.

## Data Flow (Example)

**User Query**: "Why is the payroll system slow?"

1.  **Agent** receives query.
2.  **Agent** decides to call `search_tickets("payroll system slow")`.
3.  **MCP Server** forwards request to `RAG Service`.
4.  **RAG Service** queries Azure AI Search and returns top 5 tickets.
5.  **Agent** reviews summaries. Sees Ticket #555 "Database latency high".
6.  **Agent** decides to investigate #555. Calls `get_ticket_relationships("555")`.
7.  **MCP Server** forwards to `Graph Service`.
8.  **Graph Service** returns "Ticket #555 BLOCKED_BY Ticket #500 (Server Patching)".
9.  **Agent** synthesizes: "The payroll system is slow because of high database latency (Ticket #555), which is currently blocked by ongoing server patching (Ticket #500)."

## Production Readiness
- **Tracing**: Full visibility into the Agent -> MCP -> Service chain via OpenTelemetry.
- **Isolation**: Services run in separate containers/processes.
- **Standardization**: MCP ensures the Agent can easily be swapped (e.g., to Claude Desktop or another client) without changing the backend.
