# Azure Setup Guide

Use this guide to stand up the entire stack on a fresh Azure subscription (the new-account \$300 credit easily covers the footprint below for multiple days of testing).

## 1. Prerequisites

```bash
az login
az upgrade
az extension add --name containerapp --upgrade
az extension add --name ml --upgrade
```

- Node 18+ and Python 3.11+ installed locally.
- Docker / BuildKit for image builds.
- Access to an Azure OpenAI resource (request quota if needed).

## 2. Resource Planning

| Resource                         | Purpose                                                | Suggested SKU                |
| -------------------------------- | ------------------------------------------------------ | ---------------------------- |
| Resource Group                   | Logical container                                      | `rg-it-ticket-rag`           |
| Azure Container Registry         | Stores service images                                  | Basic tier (ACR)             |
| Azure Container Apps Environment | Hosts ingestion/RAG/frontend                           | Consumption                  |
| Azure Storage Account            | Blob storage for raw tickets/logs                      | Standard LRS                 |
| Azure AI Search                  | Hybrid retrieval                                       | Standard S1                  |
| Azure OpenAI                     | GPT-4o-mini + text-embedding-3-large                   | Standard                     |
| Azure Application Insights       | Central logging                                        | Workspace-based              |
| Azure Key Vault                  | Secret store for keys/connection strings               | Standard                     |
| Neo4j AuraDB or VM               | Graph database                                         | Aura Professional or NCas VM |
| Azure ML Workspace (optional)    | Cross-encoder reranker + Prompt Flow Evaluate endpoint | Basic                        |

> **Tip:** Keep all resources in the same region (ex: `eastus2`) to minimize egress costs from your \$300 credit.

## 3. Create Core Resources

```bash
RESOURCE_GROUP=rg-it-ticket-rag
CENTRAL_LOCATION=centralindia        # ACA, ACR, Search, Key Vault, Insights, CAE
AOAI_LOCATION=eastus                 # Azure OpenAI only

ACR_NAME=itcragrepo
ACA_ENV=it-ticket-aca
SEARCH_NAME=itticketsearch
OPENAI_NAME=itticket-aoai
KEYVAULT_NAME=kv-it-ticket
APPINSIGHTS_NAME=it-ticket-ai

# Core resource group (pick the region where most services live)
az group create -n $RESOURCE_GROUP -l $CENTRAL_LOCATION

# Container Registry, Key Vault, App Insights, Container Apps env all in Central India
az acr create -n $ACR_NAME -g $RESOURCE_GROUP -l $CENTRAL_LOCATION --sku Basic
az keyvault create -n $KEYVAULT_NAME -g $RESOURCE_GROUP -l $CENTRAL_LOCATION
az monitor app-insights component create -g $RESOURCE_GROUP -l $CENTRAL_LOCATION -a $APPINSIGHTS_NAME
az containerapp env create -g $RESOURCE_GROUP -n $ACA_ENV -l $CENTRAL_LOCATION

# Azure AI Search in Central India
az search service create -n $SEARCH_NAME -g $RESOURCE_GROUP -l $CENTRAL_LOCATION --sku standard

# Azure OpenAI must be in East US
az cognitiveservices account create \
  -n $OPENAI_NAME -g $RESOURCE_GROUP -l $AOAI_LOCATION \
  --kind OpenAI --sku S0

```

Store secrets (Search admin key, Azure OpenAI key, Neo4j password, Prompt Flow key) inside Key Vault:

```bash
SEARCH_KEY=$(az search admin-key show -g $RESOURCE_GROUP --service-name $SEARCH_NAME --query primaryKey -o tsv)
AZURE_OPENAI_KEY=$(az cognitiveservices account keys list -n $OPENAI_NAME -g $RESOURCE_GROUP --query key1 -o tsv)
az keyvault secret set --vault-name $KEYVAULT_NAME --name search-key --value $SEARCH_KEY
az keyvault secret set --vault-name $KEYVAULT_NAME --name aoai-key --value $AZURE_OPENAI_KEY
```

## 4. Neo4j Options

1. **Neo4j AuraDB Professional** – quickest path. Provision via <https://console.neo4j.io/>. Capture Bolt URI, user, password.
2. **Self-managed on Azure VM** – deploy `neo4j-enterprise` marketplace image into the same VNet; lock down to Container Apps subnet only.

## 5. Build & Push Images

```bash
REGISTRY=$ACR_NAME.azurecr.io
az acr login -n $ACR_NAME

# In repo root
docker build -t $REGISTRY/ingestion-service:latest ingestion_service
docker push $REGISTRY/ingestion-service:latest
docker build -t $REGISTRY/rag-service:latest rag_service
docker push $REGISTRY/rag-service:latest
docker build -t $REGISTRY/graph-service:latest graph_service
docker push $REGISTRY/graph-service:latest
docker build -t $REGISTRY/rag-frontend:latest frontend
docker push $REGISTRY/rag-frontend:latest
```

> The RAG service image bundles Semantic Kernel. On startup it registers Azure OpenAI chat + embedding connectors and a semantic memory plugin, so ensure the AOAI credentials are present in your environment variables before deploying.

## 6. Configure Environment Variables & Secrets

- Copy `env.sample` → `.env` for local development.
- In production, reference Key Vault secrets from ACA. Example:

```bash
az containerapp secret set --name rag-service --resource-group $RESOURCE_GROUP \
  --secrets search-key=secretref:keyvault:$KEYVAULT_NAME/secret/search-key
```

Environment variables expected by services:

| Variable                                                                                | Used By                     | Description                               |
| --------------------------------------------------------------------------------------- | --------------------------- | ----------------------------------------- |
| `SEARCH_ENDPOINT`, `SEARCH_KEY`, `SEARCH_INDEX_NAME`                                    | Ingestion + RAG             | Azure AI Search endpoint/key/index.       |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_KEY`, `CHAT_COMPLETION_MODEL`, `EMBEDDING_MODEL` | Ingestion + RAG             | Azure OpenAI credentials + models.        |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`                                             | Ingestion + RAG + Graph API | Neo4j Bolt connection.                    |
| `PROMPT_FLOW_EVAL_URL`, `PROMPT_FLOW_EVAL_KEY`                                          | RAG                         | Azure Prompt Flow Evaluate REST endpoint. |
| `APPINSIGHTS_CONNECTION_STRING`                                                         | RAG                         | Application Insights logging.             |
| `VITE_RAG_API`                                                                          | Frontend                    | Public base URL of the RAG Container App. |

## 7. Deploy Container Apps

Each YAML template under `infra/aca/` references placeholders (e.g., `${ACR_LOGIN_SERVER}`). Replace them via environment variable substitution or `envsubst`. Example for the RAG service:

```bash
export AZURE_REGION=$LOCATION
export ACA_ENV_ID=$(az containerapp env show -n $ACA_ENV -g $RESOURCE_GROUP --query id -o tsv)
export ACR_LOGIN_SERVER=$REGISTRY
export ACR_USERNAME=$(az acr credential show -n $ACR_NAME --query username -o tsv)
export ACR_PASSWORD=$(az acr credential show -n $ACR_NAME --query passwords[0].value -o tsv)

envsubst < infra/aca/rag.yaml > /tmp/rag.yaml
az containerapp create -g $RESOURCE_GROUP -n rag-service --yaml /tmp/rag.yaml
```

Deploy ingestion, graph, and frontend apps the same way. Point `RAG_API_BASE` (frontend) to the RAG container’s FQDN.

## 8. Initial Data Load

Call the ingestion endpoint once per dataset refresh:

```bash
curl -X POST "https://<ingestion-app>.azurecontainerapps.io/ingest" \
  -H "Content-Type: application/json" -d '{}'
```

Monitor Application Insights logs or Container Apps revisions for status updates.

## 9. Cost Guard Rails

- Shut down unused Container Apps (`az containerapp revisions deactivate`).
- Scale Azure AI Search partitions down when idle.
- Pause Neo4j Aura instance outside demos.
- Delete resource group when finished to restore unused credit.
