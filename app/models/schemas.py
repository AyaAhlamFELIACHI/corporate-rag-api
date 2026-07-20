"""
Schémas Pydantic utilisés dans l'API (validation des entrées/sorties).
"""
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    INDEXED = "indexed"
    FAILED = "failed"


class ChunkMetadata(BaseModel):
    """Métadonnées attachées à chaque chunk indexé dans Qdrant (payload)."""
    document_id: str
    document_name: str
    chunk_index: int
    page_number: Optional[int] = None
    chunk_type: str = "text"  # "text" ou "table"
    owner_id: Optional[str] = None       # pour le contrôle d'accès (étape 5)
    department: Optional[str] = None     # pour le contrôle d'accès (étape 5)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    status: DocumentStatus
    message: str


class DocumentIngestResult(BaseModel):
    document_id: str
    filename: str
    status: DocumentStatus
    chunks_indexed: int
    pages_processed: int
    tables_found: int
    error: Optional[str] = None


class Chunk(BaseModel):
    """Représente un chunk de texte prêt à être embeddé et indexé."""
    text: str
    metadata: ChunkMetadata


class SearchResult(BaseModel):
    text: str
    score: float
    metadata: dict[str, Any]


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, description="Question posée par l'utilisateur")
    top_k: Optional[int] = Field(default=None, description="Nombre de chunks à récupérer (défaut = config)")
    department: Optional[str] = Field(default=None, description="Filtre optionnel sur le département (contrôle d'accès)")


class QuerySource(BaseModel):
    document_name: str
    page_number: Optional[int] = None
    score: float
    excerpt: str


class QueryResponse(BaseModel):
    answer: str
    sources: list[QuerySource]
    cached: bool = False


class UserPublic(BaseModel):
    username: str
    department: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
