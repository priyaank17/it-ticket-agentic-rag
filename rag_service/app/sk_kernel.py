"""Semantic Kernel bootstrap utilities."""

from __future__ import annotations

from functools import lru_cache
from typing import Dict

from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion, AzureTextEmbedding
from semantic_kernel.core_plugins.text_memory_plugin import TextMemoryPlugin
from semantic_kernel.memory import SemanticTextMemory, VolatileMemoryStore

from .config import get_settings


@lru_cache()
def build_kernel() -> tuple[Kernel, Dict[str, object]]:
    """Create a configured Semantic Kernel instance with Azure OpenAI + memory."""
    settings = get_settings()
    kernel = Kernel()

    chat_service = AzureChatCompletion(
        service_id="azure-chat",
        api_key=settings.azure_openai_key,
        deployment_name=settings.chat_model,
        endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
    )
    embedding_service = AzureTextEmbedding(
        service_id="azure-embedding",
        api_key=settings.azure_openai_key,
        deployment_name=settings.embedding_model,
        endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version
    )

    kernel.add_service(chat_service)
    kernel.add_service(embedding_service)

    memory = SemanticTextMemory(storage=VolatileMemoryStore(), embeddings_generator=embedding_service)
    kernel.add_plugin(TextMemoryPlugin(memory=memory), plugin_name="memory")

    return kernel, {"chat": chat_service, "embedding": embedding_service, "memory": memory}

