# IT Ticket Graph Hybrid RAG

Multi-agent, hybrid Graph + Vector Retrieval-Augmented Generation system for large-scale IT ticket analytics. The platform ingests 10k+ historical tickets, enriches metadata, indexes semantic chunks into Azure AI Search, builds a Neo4j relationship graph, and serves a grounded chat experience with Azure OpenAI + Prompt Flow evaluation. The runtime is orchestrated via Semantic Kernel skills (planner/retriever/graph/answer/eval) with shared semantic memory. All services are deployable to Azure Container Apps (ACA) and are wired for Application Insights logging.

<img width="3600" height="1996" alt="image" src="https://github.com/user-attachments/assets/64f319c8-4c52-4af5-8414-4f39c77c74d4" />



## Repository Layout

| Path | Description |
| --- | --- |
| `ingestion_service/` | FastAPI worker that preprocesses IT tickets, chunks content, generates embeddings, indexes Azure AI Search, and writes Neo4j relationships. |
| `rag_service/` | Semantic Kernel multi-agent orchestrator (skills + planner + memory). |
| `graph_service/` | Thin Neo4j API for graph traversal and debugging. |
| `frontend/` | Vite + React chat client with modern UI, ACA-ready Dockerfile, and evaluation insight cards. |
| `infra/aca/` | Container App YAML templates showing how to wire images, registries, secrets, and env vars on Azure. |
| `docs/` | Architecture deep dive, Azure setup guide, Prompt Flow evaluation instructions, and Mermaid diagrams. |

## Quickstart (Local)

1. **Python env**

   ```bash
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r ingestion_service/requirements.txt -r rag_service/requirements.txt -r graph_service/requirements.txt
   ```

2. **Set env vars** (copy `env.sample` → `.env` and fill Azure Search/OpenAI/Neo4j details). All services load the same `.env`.
3. **Run ingestion once**

   ```bash
   uvicorn ingestion_service.app.main:app --port 8001 --reload
   curl -X POST http://localhost:8001/ingest -H "Content-Type: application/json" -d '{}'
   ```

4. **Start RAG + graph APIs**

   ```bash
   uvicorn rag_service.app.main:app --port 8000 --reload
   uvicorn graph_service.app.main:app --port 8002 --reload
   ```

   The RAG API now boots a Semantic Kernel instance, loads planner/retriever/graph/answer/evaluator skills, and persists chat history into the built-in memory store.

5. **Launch frontend**

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

Detailed deployment guidance, Azure resource creation, environment variable mapping, and Prompt Flow evaluator configuration live in `docs/`.
