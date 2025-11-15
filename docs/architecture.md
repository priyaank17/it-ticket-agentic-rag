## Architecture Overview

IT Ticket Graph Hybrid RAG blends structured graph reasoning + dense vector retrieval to keep answers grounded in millions of IT tickets.

### High-Level Diagram

```mermaid
flowchart LR
    subgraph Data["Data Management"]
        JSON[10k ticket JSON] -->|normalize| IngestApp
        IngestApp -->|embeddings| AzureSearch[(Azure AI Search)]
        IngestApp -->|relationships| Neo4j[(Neo4j Aura / VM)]
    end

    subgraph Runtime["Runtime Services"]
        AzureSearch --> Retriever
        Neo4j --> GraphAgent
        Retriever --> Reranker
        GraphAgent --> Reranker
        Reranker --> LLM
        LLM --> Evaluator
        Evaluator --> Frontend
    end

    subgraph Azure["Azure Platform"]
        ACA1(ACA: ingestion):::aca
        ACA2(ACA: RAG):::aca
        ACA3(ACA: Frontend):::aca
        ACR(Azure Container Registry)
        AppInsights[(Application Insights)]
        KeyVault[(Key Vault)]
    end

    JSON --> ACA1
    ACA1 --> AzureSearch
    ACA1 --> Neo4j
    ACA2 --> AzureSearch
    ACA2 --> Neo4j
    ACA2 --> AppInsights
    ACA3 --> ACA2
    ACA2 --> KeyVault
    ACA1 --> KeyVault

    classDef aca fill:#0f172a,stroke:#38bdf8,color:#e2e8f0;
```

### Subsystems

1. **Offline ingestion (ingestion_service)**
   - Loads the provided `it_tickets_10000.json`.
   - Normalizes records (IDs, timestamps, labels, attachments).
   - Runs SmartDocs-style chunking: semantic description windows, log slices, per-comment chunks, OCR attachments.
   - Generates embeddings with Azure OpenAI (fallback deterministic hashing keeps tests runnable without secrets).
   - Writes hybrid-friendly documents into Azure AI Search (BM25, semantic, HNSW vector index).
   - Mirrors tickets to Neo4j: ticket nodes, labels, components, error signatures, relationships (duplicate/blocks/depends).

2. **Multi-agent runtime (rag_service)**
   - `planner_agent`: infers filters, graph needs, and retrieval knobs from the query.
   - `retriever_agent`: hybrid Azure AI Search query (semantic + vector + metadata filter).
   - `graph_agent`: expands to related tickets with Neo4j multi-hop traversal.
   - `reranker`: optional Azure ML cross-encoder endpoint, falls back to semantic scores.
   - `answer_agent`: GPT-4o-mini on Azure OpenAI with explicit grounding instructions and citation tracking.
   - `evaluator_agent`: calls Azure Prompt Flow Evaluate when configured; otherwise heuristic groundedness scoring.
   - **Semantic Kernel glue**: all agents are registered as Semantic Kernel skills that share an Azure OpenAI-enabled kernel, auto planner, and volatile semantic memory for persisting chat traces.

3. **Frontend (frontend)**
   - Vite + React chat with ACA-ready Dockerfile.
   - Insight panel shows plan knobs, Prompt Flow metrics, and ticket citations.
   - Session logging via `sessionStorage` for simple UX telemetry.

4. **Graph API (graph_service)**
   - Fast path for visualizing Neo4j traversals or debugging relationships.

### Observability & Security

- **Logging**: Python `logging` configured on ingestion + RAG; ready for Application Insights via `APPINSIGHTS_CONNECTION_STRING`.
- **Secrets**: `.env` for local dev, Key Vault + ACA secrets in production (see `infra/aca/*.yaml`).
- **Network**: In production enable VNet integration on Container Apps, private endpoints for Search/OpenAI, and restrict Neo4j inbound rules.
- **Scaling**: ACA revisions + min/max replicas, Azure AI Search partitions, Neo4j Aura Enterprise auto-scale.

### Data Contracts

- Chunks carry metadata fields required for filters (`device`, `driver_version`, `labels`, `error_signatures`, `metadata_json`).
- Graph ingestion expects normalized lists: `related_tickets`, `duplicates`, `blocks`, `blocked_by`, `dependencies`.
- RAG service returns `{answer, citations, plan, evaluation}` for frontend/automation consumers.
