cat <<'EOF' > provision.sh
#!/usr/bin/env bash
set -euo pipefail

RESOURCE_GROUP=rg-it-ticket-rag
CENTRAL_LOCATION=centralindia
AOAI_LOCATION=eastus
ACR_NAME=itcragrepo
ACA_ENV=it-ticket-aca
SEARCH_NAME=itticketsearch
OPENAI_NAME=itticket-aoai
KEYVAULT_NAME=kv-it-ticket
APPINSIGHTS_NAME=it-ticket-ai

az group create -n "$RESOURCE_GROUP" -l "$CENTRAL_LOCATION"
az acr create -n "$ACR_NAME" -g "$RESOURCE_GROUP" -l "$CENTRAL_LOCATION" --sku Basic
az keyvault create -n "$KEYVAULT_NAME" -g "$RESOURCE_GROUP" -l "$CENTRAL_LOCATION"
az monitor app-insights component create -g "$RESOURCE_GROUP" -l "$CENTRAL_LOCATION" -a "$APPINSIGHTS_NAME"
az containerapp env create -g "$RESOURCE_GROUP" -n "$ACA_ENV" -l "$CENTRAL_LOCATION"
az search service create -n "$SEARCH_NAME" -g "$RESOURCE_GROUP" -l "$CENTRAL_LOCATION" --sku standard
az cognitiveservices account create \
  -n "$OPENAI_NAME" -g "$RESOURCE_GROUP" -l "$AOAI_LOCATION" \
  --kind OpenAI --sku S0
EOF

chmod +x provision.sh
./provision.sh
