"""
Service d'interaction avec Qdrant : création de la collection, indexation
et recherche vectorielle.

Utilise AsyncQdrantClient pour rester cohérent avec l'architecture async de FastAPI.
"""
import uuid

from loguru import logger
from qdrant_client import AsyncQdrantClient, models

from app.core.config import get_settings

settings = get_settings()


class QdrantService:
    def __init__(self) -> None:
        self.client = AsyncQdrantClient(host=settings.QDRANT_HOST, port=settings.QDRANT_PORT)
        self.collection_name = settings.QDRANT_COLLECTION_NAME

    async def ensure_collection(self) -> None:
        """Crée la collection si elle n'existe pas déjà. À appeler au démarrage de l'app."""
        exists = await self.client.collection_exists(self.collection_name)
        if not exists:
            await self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(
                    size=settings.EMBEDDING_DIMENSION,
                    distance=models.Distance.COSINE,
                ),
            )
            # Index sur owner_id / department pour permettre un filtrage rapide (contrôle d'accès, étape 5)
            await self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="owner_id",
                field_schema=models.PayloadSchemaType.KEYWORD,
            )
            await self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name="document_id",
                field_schema=models.PayloadSchemaType.KEYWORD,
            )
            logger.info(f"Collection Qdrant '{self.collection_name}' créée.")
        else:
            logger.info(f"Collection Qdrant '{self.collection_name}' déjà existante.")

    async def upsert_chunks(
        self,
        chunks: list[dict],
        embeddings: list[list[float]],
    ) -> int:
        """Indexe une liste de chunks (texte + métadonnées) avec leurs embeddings associés."""
        points = [
            models.PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding,
                payload={**chunk},
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]
        await self.client.upsert(collection_name=self.collection_name, points=points)
        logger.info(f"{len(points)} chunks indexés dans Qdrant.")
        return len(points)

    async def search(
        self,
        query_vector: list[float],
        top_k: int,
        filters: models.Filter | None = None,
    ) -> list[models.ScoredPoint]:
        """Recherche les chunks les plus proches d'un vecteur de requête, avec filtres optionnels."""
        results = await self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=top_k,
            query_filter=filters,
            with_payload=True,
        )
        return results.points

    async def delete_document(self, document_id: str) -> None:
        """Supprime tous les chunks associés à un document donné (utile pour ré-indexer ou nettoyer)."""
        await self.client.delete(
            collection_name=self.collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[models.FieldCondition(key="document_id", match=models.MatchValue(value=document_id))]
                )
            ),
        )
        logger.info(f"Chunks du document {document_id} supprimés de Qdrant.")


qdrant_service = QdrantService()
