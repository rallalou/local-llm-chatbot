import os
from dataclasses import dataclass
from typing import Optional, List

from PyPDF2 import PdfReader
import docx


# ---------
# Résultat structuré (propre et utile pour debug)
# ---------
@dataclass
class ExtractionResult:
    text: str
    pages: Optional[int] = None          # pour PDF : nombre de pages
    warnings: Optional[List[str]] = None # ex: "pdf scanné", "texte vide", etc.


# ---------
# Helpers
# ---------
def _safe_read_text_file(path: str) -> str:
    # errors="ignore" évite que l’extraction plante à cause d’un caractère illisible
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def _extract_pdf_text(path: str, max_pages: Optional[int] = None) -> ExtractionResult:
    """
    Extrait le texte d'un PDF texte.
    Si le PDF est scanné/ image -> souvent vide => on renvoie un warning.
    """
    reader = PdfReader(path)
    total_pages = len(reader.pages)
    warnings: List[str] = []

    pages_to_read = total_pages
    if max_pages is not None:
        pages_to_read = min(total_pages, max_pages)
        if pages_to_read < total_pages:
            warnings.append(f"PDF tronqué: {pages_to_read}/{total_pages} pages lues (max_pages).")

    parts: List[str] = []
    for i in range(pages_to_read):
        page = reader.pages[i]
        page_text = page.extract_text() or ""
        parts.append(page_text)

    text = "\n".join(parts).strip()

    if not text:
        warnings.append("Aucun texte extrait: PDF scanné ou protégé possible (OCR nécessaire).")

    return ExtractionResult(text=text, pages=total_pages, warnings=warnings or None)


def _extract_docx_text(path: str) -> ExtractionResult:
    """
    Extrait le texte des paragraphes d'un DOCX.
    """
    d = docx.Document(path)
    paragraphs = [p.text for p in d.paragraphs if p.text and p.text.strip()]
    text = "\n".join(paragraphs).strip()

    warnings: List[str] = []
    if not text:
        warnings.append("Aucun texte trouvé dans le DOCX (document vide ou contenu non textuel).")

    return ExtractionResult(text=text, pages=None, warnings=warnings or None)


# ---------
# API publique (celle que tu appelles depuis app.py)
# ---------
def extract_doc_text(path: str, *, max_chars: int = 12000, max_pages: Optional[int] = None) -> ExtractionResult:
    """
    Extraction unifiée:
    - .pdf  -> PyPDF2
    - .docx -> python-docx
    - .txt  -> lecture simple
    - sinon -> texte vide

    max_chars limite la taille finale (important pour ne pas exploser le prompt du modèle).
    max_pages limite le nombre de pages lues pour les PDF.
    """
    ext = os.path.splitext(path)[1].lower()
    warnings: List[str] = []

    if ext == ".pdf":
        result = _extract_pdf_text(path, max_pages=max_pages)
    elif ext == ".docx":
        result = _extract_docx_text(path)
    elif ext == ".txt":
        text = _safe_read_text_file(path).strip()
        if not text:
            warnings.append("Fichier TXT vide.")
        result = ExtractionResult(text=text, warnings=warnings or None)
    else:
        result = ExtractionResult(text="", warnings=[f"Extension non supportée: {ext}"])

    # Limiter le texte (pour usage chatbot)
    if result.text and len(result.text) > max_chars:
        result.text = result.text[:max_chars].rstrip()
        if result.warnings is None:
            result.warnings = []
        result.warnings.append(f"Texte tronqué à {max_chars} caractères (max_chars).")

    return result