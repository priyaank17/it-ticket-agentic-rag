## Evaluation with Azure Foundry Prompt Flow

Azure Foundry (Azure AI Studio) includes **Prompt Flow Evaluate** flows that score groundedness, coherence, and citation usage. The RAG service integrates with this evaluator via `PROMPT_FLOW_EVAL_URL` + `PROMPT_FLOW_EVAL_KEY`.

### 1. Create an Evaluation Flow

1. Navigate to [AI Studio](https://ai.azure.com) → your Azure AI project.
2. Go to **Prompt flow** → **Evaluate** → **+ Create**.
3. Select the `question_answering_groundedness` template (or build a custom flow).
4. Configure data sources:
   - **Inputs**: question, answer, citations (array of ticket IDs).
   - **LLM connections**: point to your Azure OpenAI deployment (same region/model as runtime).
5. Save the flow and run a quick dry run with sample Q/A pairs exported from the frontend (download `sessionStorage` JSON if needed).

### 2. Publish the Evaluate Endpoint

1. In the flow, choose **Deploy** → **Online endpoint**.
2. Select an existing Azure ML workspace (created during setup) and deploy with SKU `Standard_E2s_v3` or similar.
3. After deployment, capture:
   - `PROMPT_FLOW_EVAL_URL`: `https://<region>.inference.ml.azure.com/score` style endpoint.
   - `PROMPT_FLOW_EVAL_KEY`: one of the endpoint keys.

Store the key in Key Vault and pass it to the RAG Container App as shown in `infra/aca/rag.yaml`.

### 3. Runtime Contract

`evaluator_agent` posts the following payload:

```json
{
  "question": "How do we fix CUDA illegal access on A100 nodes?",
  "answer": "… grounded response …",
  "citations": ["IT-1422", "IT-1088"]
}
```

Your Prompt Flow should respond with:

```json
{
  "grounded": true,
  "relevance": 0.92,
  "feedback": "Citations reference matching tickets."
}
```

Unset `PROMPT_FLOW_EVAL_URL`/`KEY` to fall back to lightweight heuristic scoring (grounded if citations exist, relevance scaled by retrieval confidence).

### 4. Offline Evaluation Loop

1. Export historical queries + golden answers into a CSV.
2. Use `az ml online-endpoint invoke` to batch score:
   ```bash
   az ml online-endpoint invoke -n promptflow-eval -w <workspace> --request-file payload.json
   ```
3. Persist scores in Azure Blob or Kusto for dashboards.

### 5. Surfacing Results

The React frontend surfaces `grounded` + `relevance` values inside the Insights panel. Extend this by:

- Coloring chat bubbles when groundedness < 0.7.
- Logging evaluation metadata to Application Insights (`customDimensions.promptFlowScore`).

This closes the loop between automated QA (Prompt Flow) and user-facing trust indicators.

