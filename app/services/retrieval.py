"""
Service de retrieval : transforme une question en vecteur, interroge Qdrant,
et retourne les chunks les plus pertinents (avec filtrage optionnel par département).
"""
import httpx
from qdrant_client import models

from app.core.config import get_settings
from app.models.schemas import QuerySource
from app.services.embeddings import embedding_service
from app.services.qdrant_service import qdrant_service

settings = get_settings()


def _build_filter(department: str | None) -> models.Filter | None:
    if not department:
        return None
    return models.Filter(
        must=[models.FieldCondition(key="department", match=models.MatchValue(value=department))]
    )


async def retrieve_context(question: str, top_k: int | None = None, department: str | None = None):
    """
    Retourne les chunks pertinents pour une question, sous deux formats :
    - une liste de textes bruts (pour construire le prompt LLM)
    - une liste de QuerySource (pour citer les sources dans la réponse à l'utilisateur)
    """
    top_k = top_k or settings.TOP_K_RESULTS

    async with httpx.AsyncClient() as client:
        query_vector = await embedding_service.embed_text(question, client)

    results = await qdrant_service.search(
        query_vector=query_vector,
        top_k=top_k,
        filters=_build_filter(department),
    )

    context_texts = [point.payload["text"] for point in results]
    sources = [
        QuerySource(
            document_name=point.payload.get("document_name", "inconnu"),
            page_number=point.payload.get("page_number"),
            score=point.score,
            excerpt=point.payload["text"][:200] + ("..." if len(point.payload["text"]) > 200 else ""),
        )
        for point in results
    ]

    return context_texts, sources
