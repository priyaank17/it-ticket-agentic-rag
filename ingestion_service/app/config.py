"""Configuration helpers for the ingestion service."""

from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load a local .env if present so developers can run the service without
# exporting dozens of variables manually.
load_dotenv()


class Settings(BaseSettings):
    """Central place to keep all ingestion-related settings."""

    # Azure AI Search
    search_endpoint: str = Field(..., env="SEARCH_ENDPOINT")
    search_key: str = Field(..., env="SEARCH_KEY")
    search_index_name: str = Field("it-ticket-hybrid", env="SEARCH_INDEX_NAME")

    # Embeddings / Azure OpenAI
    embedding_model: str = Field("text-embedding-3-large", env="EMBEDDING_MODEL")
    embedding_dimensions: int = Field(1536, env="EMBEDDING_DIMENSIONS")
    azure_openai_endpoint: Optional[str] = Field(None, env="AZURE_OPENAI_ENDPOINT")
    azure_openai_key: Optional[str] = Field(None, env="AZURE_OPENAI_KEY")
    azure_openai_api_version: str = Field("2024-05-01-preview", env="AZURE_OPENAI_API_VERSION")

    # Neo4j
    neo4j_uri: str = Field("bolt://localhost:7687", env="NEO4J_URI")
    neo4j_user: str = Field("neo4j", env="NEO4J_USER")
    neo4j_password: str = Field("neo4j", env="NEO4J_PASSWORD")

    # Misc
    dataset_path: str = Field("../it_tickets_10000.json", env="TICKETS_DATASET_PATH")
    default_chunk_window: int = Field(180, env="CHUNK_WINDOW")
    default_chunk_overlap: int = Field(25, env="CHUNK_OVERLAP")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache()
def get_settings() -> Settings:
    """Cache settings so multiple modules read the same values."""
    return Settings()
