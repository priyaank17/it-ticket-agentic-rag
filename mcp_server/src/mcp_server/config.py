from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    RAG_SERVICE_URL: str = "http://localhost:8000"
    GRAPH_SERVICE_URL: str = "http://localhost:8002"
    
    class Config:
        env_prefix = "MCP_"

settings = Settings()
