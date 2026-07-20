"""
Génération d'embeddings via Ollama (modèle local, ex: nomic-embed-text).
Client HTTP async pour ne jamais bloquer l'event loop de FastAPI.
"""
import asyncio

import httpx
from loguru import logger

from app.core.config import get_settings

settings = get_settings()


class EmbeddingService:
    def __init__(self) -> None:
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_EMBEDDING_MODEL

    async def embed_text(self, text: str, client: httpx.AsyncClient) -> list[float]:
        """Génère l'embedding d'un texte unique."""
        response = await client.post(
            f"{self.base_url}/api/embeddings",
            json={"model": self.model, "prompt": text},
            timeout=60.0,
        )
        response.raise_for_status()
        return response.json()["embedding"]

    async def embed_batch(self, texts: list[str], max_concurrency: int = 5) -> list[list[float]]:
        """
        Génère les embeddings d'une liste de textes en parallèle (avec limite de concurrence
        pour ne pas saturer Ollama, qui traite généralement les requêtes séquentiellement en local).
        """
        semaphore = asyncio.Semaphore(max_concurrency)

        async with httpx.AsyncClient() as client:

            async def _embed_with_limit(text: str) -> list[float]:
                async with semaphore:
                    return await self.embed_text(text, client)

            logger.info(f"Génération de {len(texts)} embeddings via Ollama ({self.model})...")
            embeddings = await asyncio.gather(*[_embed_with_limit(t) for t in texts])
            return list(embeddings)


embedding_service = EmbeddingService()
