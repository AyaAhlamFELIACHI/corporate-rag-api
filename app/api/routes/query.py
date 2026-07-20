"""
Endpoint principal du pipeline RAG : recherche vectorielle + génération de réponse par le LLM.
Deux variantes : réponse complète (JSON) ou réponse en streaming (texte progressif).
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from loguru import logger

from app.api.dependencies import get_current_user
from app.models.schemas import QueryRequest, QueryResponse
from app.services.cache_service import cache_service
from app.services.llm_service import llm_service
from app.services.retrieval import retrieve_context
from app.services.user_store import User

router = APIRouter()


def _resolve_department(current_user: User) -> str | None:
    """
    Détermine le filtre de département à appliquer à la recherche :
    - un utilisateur "normal" (avec un department défini) est toujours restreint à SON département,
      quoi qu'il envoie dans la requête — on ne fait jamais confiance à un filtre client pour la sécurité.
    - un utilisateur sans département (ex: admin) a accès à tous les documents (pas de filtre).
    """
    return current_user.department


@router.post("", response_model=QueryResponse)
async def query_documents(request: QueryRequest, current_user: User = Depends(get_current_user)):
    """
    Interroge les documents indexés : vérifie d'abord le cache Redis (clé = hash de la question
    normalisée + filtres), et ne déclenche la recherche vectorielle + l'appel LLM que si absent.
    Le résultat est automatiquement restreint aux documents du département de l'utilisateur.
    """
    department = _resolve_department(current_user)

    cached_response = await cache_service.get(question=request.question, department=department, top_k=request.top_k)
    if cached_response is not None:
        logger.info(f"Réponse servie depuis le cache pour : '{request.question[:50]}...'")
        return cached_response

    context_texts, sources = await retrieve_context(
        question=request.question,
        top_k=request.top_k,
        department=department,
    )

    answer = await llm_service.generate(question=request.question, context_chunks=context_texts)

    response = QueryResponse(answer=answer, sources=sources, cached=False)

    await cache_service.set(question=request.question, department=department, top_k=request.top_k, response=response)

    logger.info(
        f"Requête traitée pour {current_user.username} (dept={department}) : "
        f"'{request.question[:50]}...' — {len(sources)} sources utilisées."
    )

    return response


@router.post("/stream")
async def query_documents_stream(request: QueryRequest, current_user: User = Depends(get_current_user)):
    """
    Même pipeline que /query, mais la réponse du LLM est streamée token par token.
    Filtrage par département identique à /query.
    """
    department = _resolve_department(current_user)

    context_texts, _sources = await retrieve_context(
        question=request.question,
        top_k=request.top_k,
        department=department,
    )

    async def event_generator():
        async for token in llm_service.generate_stream(question=request.question, context_chunks=context_texts):
            yield token

    return StreamingResponse(event_generator(), media_type="text/plain")


@router.delete("/cache")
async def clear_cache(current_user: User = Depends(get_current_user)):
    """
    Vide le cache des requêtes RAG. Réservé aux administrateurs (department=None) pour éviter
    qu'un utilisateur standard ne puisse dégrader les performances de tous les autres.
    """
    if current_user.department is not None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Action réservée aux administrateurs.")

    n_deleted = await cache_service.invalidate_all()
    return {"message": "Cache vidé.", "entries_deleted": n_deleted}
