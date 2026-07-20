"""
Service de cache Redis : évite de ré-interroger le LLM (coûteux en temps/API) pour
des questions identiques ou très similaires déjà traitées.

Stratégie : clé de cache = hash(question normalisée + department + top_k).
Un cache exact match est simple et robuste ; un cache sémantique (par similarité
d'embeddings) serait une amélioration possible mais ajoute de la complexité —
à mentionner comme piste d'évolution plutôt qu'à implémenter d'entrée.
"""
import hashlib
import json

import redis.asyncio as redis
from loguru import logger

from app.core.config import get_settings
from app.models.schemas import QueryResponse

settings = get_settings()


class CacheService:
    def __init__(self) -> None:
        self._redis: redis.Redis | None = None

    def _get_client(self) -> redis.Redis:
        if self._redis is None:
            self._redis = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
                decode_responses=True,
            )
        return self._redis

    @staticmethod
    def _build_key(question: str, department: str | None, top_k: int | None) -> str:
        normalized = question.strip().lower()
        raw = f"{normalized}|{department or ''}|{top_k or ''}"
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        return f"rag:query:{digest}"

    async def get(self, question: str, department: str | None, top_k: int | None) -> QueryResponse | None:
        client = self._get_client()
        key = self._build_key(question, department, top_k)
        cached_value = await client.get(key)
        if cached_value is None:
            return None

        try:
            data = json.loads(cached_value)
            data["cached"] = True
            return QueryResponse(**data)
        except (json.JSONDecodeError, TypeError) as exc:
            logger.warning(f"Entrée de cache corrompue pour la clé {key}, ignorée : {exc}")
            return None

    async def set(self, question: str, department: str | None, top_k: int | None, response: QueryResponse) -> None:
        client = self._get_client()
        key = self._build_key(question, department, top_k)
        payload = response.model_dump(mode="json")
        await client.set(key, json.dumps(payload), ex=settings.CACHE_TTL_SECONDS)
        logger.debug(f"Réponse mise en cache (clé={key}, TTL={settings.CACHE_TTL_SECONDS}s).")

    async def invalidate_all(self) -> int:
        """Supprime toutes les entrées de cache liées aux requêtes RAG (utile après ré-indexation)."""
        client = self._get_client()
        keys = [k async for k in client.scan_iter(match="rag:query:*")]
        if keys:
            await client.delete(*keys)
        logger.info(f"{len(keys)} entrées de cache invalidées.")
        return len(keys)


cache_service = CacheService()
