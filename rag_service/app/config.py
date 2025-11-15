"""Configuration for the RAG orchestration service."""

from __future__ import annotations

from functools import lru_cache

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    # Azure AI Search
    search_endpoint: str = Field(..., env="SEARCH_ENDPOINT")
    search_key: str = Field(..., env="SEARCH_KEY")
    search_index_name: str = Field("it-ticket-hybrid", env="SEARCH_INDEX_NAME")

    # Azure OpenAI
    azure_openai_endpoint: str = Field(..., env="AZURE_OPENAI_ENDPOINT")
    azure_openai_key: str = Field(..., env="AZURE_OPENAI_KEY")
    azure_openai_api_version: str = Field("2024-05-01-preview", env="AZURE_OPENAI_API_VERSION")
    chat_model: str = Field("gpt-4o-mini", env="CHAT_COMPLETION_MODEL")
    embedding_model: str = Field("text-embedding-3-large", env="EMBEDDING_MODEL")
    embedding_dimensions: int = Field(1536, env="EMBEDDING_DIMENSIONS")

    # Reranker (Azure ML endpoint or huggingface)
    reranker_endpoint: str | None = Field(None, env="RERANKER_ENDPOINT")
    reranker_key: str | None = Field(None, env="RERANKER_KEY")

    # Neo4j
    neo4j_uri: str = Field("bolt://localhost:7687", env="NEO4J_URI")
    neo4j_user: str = Field("neo4j", env="NEO4J_USER")
    neo4j_password: str = Field("neo4j", env="NEO4J_PASSWORD")
    graph_max_hops: int = Field(2, env="GRAPH_MAX_HOPS")

    # Prompt Flow evaluation
    prompt_flow_url: str | None = Field(None, env="PROMPT_FLOW_EVAL_URL")
    prompt_flow_key: str | None = Field(None, env="PROMPT_FLOW_EVAL_KEY")

    # Observability
    app_insights_connection: str | None = Field(None, env="APPINSIGHTS_CONNECTION_STRING")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache()
def get_settings() -> Settings:
    return Settings()
