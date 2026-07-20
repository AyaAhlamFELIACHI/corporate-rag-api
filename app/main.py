"""
Point d'entrée de l'API RAG Enterprise.
Lancer avec : uvicorn app.main:app --reload
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.routes import auth, documents, query
from app.core.config import get_settings
from app.services.qdrant_service import qdrant_service

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gère le cycle de vie de l'app : initialisation au démarrage, nettoyage à l'arrêt."""
    logger.info(f"Démarrage de {settings.APP_NAME} (env={settings.ENV})")
    await qdrant_service.ensure_collection()
    yield
    logger.info("Arrêt de l'application.")


app = FastAPI(
    title=settings.APP_NAME,
    description="API asynchrone pour interroger des documents d'entreprise via un pipeline RAG.",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS — à restreindre en production aux domaines autorisés
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.DEBUG else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["monitoring"])
async def health_check():
    """Endpoint de vérification de l'état du service."""
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.ENV}


app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(documents.router, prefix="/documents", tags=["documents"])
app.include_router(query.router, prefix="/query", tags=["query"])

# Le router de cache Redis sera intégré dans le pipeline de query à l'étape 4
# (pas de nouveau router séparé — le cache s'insère directement dans query.py)
