from __future__ import annotations

from pathlib import Path

from .errors import PdfInspectionError
from .models import PdfInfo, PdfPageInfo
from .paths import sanitize_stem


class PdfInspector:
    def inspect(self, source: Path, explicit_title: str | None = None) -> PdfInfo:
        try:
            import pymupdf as fitz
        except ImportError as exc:
            raise PdfInspectionError("PyMuPDF is required. Install with: pip install PyMuPDF") from exc

        try:
            with fitz.open(str(source)) as doc:
                if doc.is_encrypted:
                    raise PdfInspectionError("Password-protected PDFs are not supported.")
                if doc.page_count <= 0:
                    raise PdfInspectionError("PDF must contain at least one page.")

                metadata = doc.metadata or {}
                metadata_title = _clean_optional(metadata.get("title"))
                title = _clean_optional(explicit_title) or metadata_title or sanitize_stem(source.name)
                pages = []
                for index in range(doc.page_count):
                    rect = doc.load_page(index).rect
                    pages.append(PdfPageInfo(index + 1, float(rect.width), float(rect.height)))

                return PdfInfo(
                    source_path=source,
                    filename=source.name,
                    title=title,
                    metadata_title=metadata_title,
                    author=_clean_optional(metadata.get("author")),
                    subject=_clean_optional(metadata.get("subject")),
                    pdf_version=_clean_optional(metadata.get("format")),
                    page_count=doc.page_count,
                    pages=tuple(pages),
                    encrypted=False,
                )
        except PdfInspectionError:
            raise
        except Exception as exc:
            raise PdfInspectionError(f"Could not inspect PDF: {exc}") from exc


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
