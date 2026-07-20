"""
Extraction du contenu d'un PDF : texte brut par page + tableaux détectés.

Deux librairies sont combinées volontairement :
- PyMuPDF (fitz) : rapide et fiable pour le texte
- pdfplumber : meilleur pour la détection fine des tableaux

Cette séparation évite de dépendre d'une seule lib qui gérerait mal l'un des deux cas.
"""
from dataclasses import dataclass, field
from typing import Optional

import fitz  # PyMuPDF
import pdfplumber
from loguru import logger


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    tables: list[list[list[str]]] = field(default_factory=list)  # liste de tableaux (liste de lignes)


@dataclass
class ExtractionResult:
    pages: list[ExtractedPage]
    total_pages: int
    total_tables: int


def _table_to_markdown(table: list[list[str]]) -> str:
    """Convertit un tableau (liste de lignes) en Markdown, plus digeste pour un LLM qu'un CSV brut."""
    if not table or not table[0]:
        return ""

    def clean_row(row: list[Optional[str]]) -> list[str]:
        return [(cell or "").strip().replace("\n", " ") for cell in row]

    header = clean_row(table[0])
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * len(header)) + " |"]
    for row in table[1:]:
        lines.append("| " + " | ".join(clean_row(row)) + " |")
    return "\n".join(lines)


def extract_pdf(file_path: str) -> ExtractionResult:
    """
    Extrait le texte et les tableaux d'un PDF, page par page.
    Le texte des tableaux est aussi inséré (en Markdown) dans le texte de la page,
    pour qu'il soit disponible au chunking sémantique comme au chunking dédié aux tableaux.
    """
    pages: list[ExtractedPage] = []
    total_tables = 0

    # --- 1. Texte avec PyMuPDF (rapide) ---
    doc = fitz.open(file_path)
    raw_texts = {i: page.get_text("text") for i, page in enumerate(doc)}
    doc.close()

    # --- 2. Tableaux avec pdfplumber ---
    with pdfplumber.open(file_path) as pdf:
        for i, plumber_page in enumerate(pdf.pages):
            page_text = raw_texts.get(i, "")
            tables = plumber_page.extract_tables() or []

            table_markdowns = []
            for table in tables:
                md = _table_to_markdown(table)
                if md:
                    table_markdowns.append(md)
                    total_tables += 1

            # On ajoute les tableaux formatés à la suite du texte de la page
            full_text = page_text
            if table_markdowns:
                full_text += "\n\n" + "\n\n".join(
                    f"[Tableau {j + 1}]\n{md}" for j, md in enumerate(table_markdowns)
                )

            pages.append(
                ExtractedPage(
                    page_number=i + 1,
                    text=full_text.strip(),
                    tables=tables,
                )
            )

    logger.info(f"Extraction terminée : {len(pages)} pages, {total_tables} tableaux détectés.")
    return ExtractionResult(pages=pages, total_pages=len(pages), total_tables=total_tables)
