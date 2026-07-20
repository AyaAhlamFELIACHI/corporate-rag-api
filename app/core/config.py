"""
Configuration centralisée de l'application.
Toutes les valeurs sont chargées depuis les variables d'environnement (.env).
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Application ---
    APP_NAME: str = "RAG Enterprise API"
    ENV: str = "development"
    DEBUG: bool = True

    # --- Qdrant (base vectorielle) ---
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333
    QDRANT_COLLECTION_NAME: str = "enterprise_docs"

    # --- Redis (cache) ---
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    CACHE_TTL_SECONDS: int = 3600  # durée de vie du cache (1h par défaut)

    # --- Ollama (LLM + embeddings, open-source, local) ---
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_LLM_MODEL: str = "llama3.1"
    OLLAMA_EMBEDDING_MODEL: str = "nomic-embed-text"
    EMBEDDING_DIMENSION: int = 768  # dimension du modèle nomic-embed-text

    # --- Chunking ---
    CHUNK_SIZE: int = 800          # taille max d'un chunk (en tokens approx.)
    CHUNK_OVERLAP: int = 100       # chevauchement entre chunks consécutifs
    TOP_K_RESULTS: int = 5         # nombre de chunks récupérés par requête

    # --- Sécurité ---
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24h

    # --- Upload ---
    UPLOAD_DIR: str = "./data/uploads"
    MAX_UPLOAD_SIZE_MB: int = 50


@lru_cache
def get_settings() -> Settings:
    """Retourne une instance mise en cache des settings (évite de relire le .env à chaque appel)."""
    return Settings()
