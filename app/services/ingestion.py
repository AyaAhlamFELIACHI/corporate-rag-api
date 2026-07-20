"""
Orchestrateur du pipeline d'ingestion :
upload -> extraction (texte + tableaux) -> chunking -> embeddings -> indexation Qdrant.
"""
import uuid
from pathlib import Path

from loguru import logger

from app.models.schemas import DocumentIngestResult, DocumentStatus
from app.services.cache_service import cache_service
from app.services.chunker import chunk_extraction_result
from app.services.embeddings import embedding_service
from app.services.pdf_extractor import extract_pdf
from app.services.qdrant_service import qdrant_service


async def ingest_pdf(
    file_path: str,
    filename: str,
    owner_id: str | None = None,
    department: str | None = None,
) -> DocumentIngestResult:
    """
    Exécute le pipeline complet d'ingestion pour un PDF donné et retourne un résumé du résultat.
    Chaque étape est journalisée ; toute exception est capturée pour retourner un statut FAILED
    plutôt que de faire planter la requête.
    """
    document_id = str(uuid.uuid4())

    try:
        # 1. Extraction du texte et des tableaux
        extraction = extract_pdf(file_path)

        # 2. Chunking sémantique
        raw_chunks = chunk_extraction_result(extraction)
        if not raw_chunks:
            return DocumentIngestResult(
                document_id=document_id,
                filename=filename,
                status=DocumentStatus.FAILED,
                chunks_indexed=0,
                pages_processed=extraction.total_pages,
                tables_found=extraction.total_tables,
                error="Aucun texte exploitable n'a été extrait du document.",
            )

        # On enrichit chaque chunk avec les métadonnées du document avant indexation
        chunks_with_metadata = [
            {
                "text": c["text"],
                "document_id": document_id,
                "document_name": filename,
                "chunk_index": c["chunk_index"],
                "page_number": c["page_number"],
                "chunk_type": c["chunk_type"],
                "owner_id": owner_id,
                "department": department,
            }
            for c in raw_chunks
        ]

        # 3. Génération des embeddings
        texts = [c["text"] for c in chunks_with_metadata]
        embeddings = await embedding_service.embed_batch(texts)

        # 4. Indexation dans Qdrant
        n_indexed = await qdrant_service.upsert_chunks(chunks_with_metadata, embeddings)

        # Un nouveau document a été indexé : les anciennes réponses en cache peuvent être obsolètes
        # (elles ne tiennent pas compte de ce nouveau contenu). On invalide donc tout le cache.
        await cache_service.invalidate_all()

        return DocumentIngestResult(
            document_id=document_id,
            filename=filename,
            status=DocumentStatus.INDEXED,
            chunks_indexed=n_indexed,
            pages_processed=extraction.total_pages,
            tables_found=extraction.total_tables,
        )

    except Exception as exc:  # noqa: BLE001 - on veut capturer toute erreur d'ingestion pour la remonter proprement
        logger.exception(f"Échec de l'ingestion du document {filename}")
        return DocumentIngestResult(
            document_id=document_id,
            filename=filename,
            status=DocumentStatus.FAILED,
            chunks_indexed=0,
            pages_processed=0,
            tables_found=0,
            error=str(exc),
        )
    finally:
        # Nettoyage du fichier temporaire uploadé
        Path(file_path).unlink(missing_ok=True)
