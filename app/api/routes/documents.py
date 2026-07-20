"""
Endpoints de gestion des documents : upload et ingestion dans le pipeline RAG.
"""
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from loguru import logger

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.models.schemas import DocumentIngestResult, DocumentStatus, DocumentUploadResponse
from app.services.ingestion import ingest_pdf
from app.services.user_store import User

router = APIRouter()
settings = get_settings()

# Stockage en mémoire du statut des documents en cours d'ingestion.
# À remplacer par une vraie base (Postgres/Redis) si le projet grandit au-delà du prototype.
_ingestion_status: dict[str, DocumentIngestResult] = {}


def _save_upload_to_disk(upload: UploadFile) -> str:
    """Sauvegarde le fichier uploadé sur disque et retourne le chemin temporaire."""
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    temp_filename = f"{uuid.uuid4()}_{upload.filename}"
    temp_path = str(Path(settings.UPLOAD_DIR) / temp_filename)

    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)

    return temp_path


async def _run_ingestion_task(
    file_path: str, filename: str, tracking_id: str, owner_id: str, department: str | None
) -> None:
    """Tâche de fond : exécute le pipeline d'ingestion et met à jour le statut suivi."""
    result = await ingest_pdf(file_path=file_path, filename=filename, owner_id=owner_id, department=department)
    _ingestion_status[tracking_id] = result


@router.post("/upload", response_model=DocumentUploadResponse, status_code=202)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """
    Upload un document PDF et lance son ingestion en arrière-plan (extraction,
    chunking, embeddings, indexation). Le document est associé au département de
    l'utilisateur qui l'uploade, ce qui déterminera qui peut ensuite l'interroger.
    Retourne immédiatement un ID de suivi (202 Accepted) : l'ingestion peut prendre du
    temps, on ne veut pas bloquer la requête HTTP.
    """
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Seuls les fichiers PDF sont acceptés pour le moment.")

    file.file.seek(0, 2)
    size_mb = file.file.tell() / (1024 * 1024)
    file.file.seek(0)
    if size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"Fichier trop volumineux ({size_mb:.1f} Mo). Limite : {settings.MAX_UPLOAD_SIZE_MB} Mo.",
        )

    temp_path = _save_upload_to_disk(file)
    tracking_id = str(uuid.uuid4())
    _ingestion_status[tracking_id] = DocumentIngestResult(
        document_id=tracking_id,
        filename=file.filename,
        status=DocumentStatus.PROCESSING,
        chunks_indexed=0,
        pages_processed=0,
        tables_found=0,
    )

    background_tasks.add_task(
        _run_ingestion_task, temp_path, file.filename, tracking_id, current_user.username, current_user.department
    )
    logger.info(
        f"Document '{file.filename}' reçu de {current_user.username} (dept={current_user.department}), "
        f"ingestion lancée (tracking_id={tracking_id})."
    )

    return DocumentUploadResponse(
        document_id=tracking_id,
        filename=file.filename,
        status=DocumentStatus.PROCESSING,
        message="Document reçu, ingestion en cours. Consultez /documents/status/{document_id} pour suivre l'avancement.",
    )


@router.get("/status/{document_id}", response_model=DocumentIngestResult)
async def get_ingestion_status(document_id: str, current_user: User = Depends(get_current_user)):
    """Retourne le statut d'ingestion d'un document (pending/processing/indexed/failed)."""
    result = _ingestion_status.get(document_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Document introuvable.")
    return result
