"""
Chunking sémantique des documents.

Stratégie : on découpe d'abord par structure (paragraphes, titres) via
RecursiveCharacterTextSplitter, avec une taille cible mesurée en tokens (via tiktoken)
plutôt qu'en caractères bruts — plus fidèle à ce que "voit" le LLM et l'embedding model.
Un overlap entre chunks consécutifs préserve le contexte aux frontières.
"""
import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter
from loguru import logger

from app.core.config import get_settings
from app.services.pdf_extractor import ExtractionResult

settings = get_settings()

_encoding = tiktoken.get_encoding("cl100k_base")


def _token_length(text: str) -> int:
    return len(_encoding.encode(text))


def _build_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        length_function=_token_length,
        # Ordre de priorité des séparateurs : on essaie de couper aux frontières
        # les plus "naturelles" possible avant de se rabattre sur des coupures plus dures.
        separators=["\n\n", "\n", ". ", " ", ""],
    )


def chunk_extraction_result(extraction: ExtractionResult) -> list[dict]:
    """
    Transforme un ExtractionResult (pages de texte) en une liste de chunks prêts à être embeddés.
    Chaque chunk garde une trace de sa page d'origine pour la traçabilité des réponses.
    """
    splitter = _build_splitter()
    chunks: list[dict] = []
    global_index = 0

    for page in extraction.pages:
        if not page.text.strip():
            continue

        page_chunks = splitter.split_text(page.text)
        for chunk_text in page_chunks:
            chunk_type = "table" if "[Tableau" in chunk_text else "text"
            chunks.append(
                {
                    "text": chunk_text,
                    "chunk_index": global_index,
                    "page_number": page.page_number,
                    "chunk_type": chunk_type,
                }
            )
            global_index += 1

    logger.info(f"Chunking terminé : {len(chunks)} chunks générés à partir de {extraction.total_pages} pages.")
    return chunks
