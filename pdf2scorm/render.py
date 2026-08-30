from __future__ import annotations

from pathlib import Path
from typing import Callable

from .config import ConversionConfig
from .errors import RenderingError
from .models import PageAsset, PdfInfo
from .paths import page_image_name


ProgressCallback = Callable[[str, int, int], None]


class PageRenderer:
    def render(
        self,
        pdf_info: PdfInfo,
        package_dir: Path,
        config: ConversionConfig,
        progress_callback: ProgressCallback | None = None,
    ) -> list[PageAsset]:
        try:
            import pymupdf as fitz
        except ImportError as exc:
            raise RenderingError("PyMuPDF is required. Install with: pip install PyMuPDF") from exc

        pages_dir = package_dir / "pages"
        pages_dir.mkdir(parents=True, exist_ok=True)
        assets: list[PageAsset] = []
        scale = config.dpi / 72
        matrix = fitz.Matrix(scale, scale)
        image_format = "jpg" if config.image_format == "jpeg" else config.image_format

        try:
            with fitz.open(str(pdf_info.source_path)) as doc:
                for index in range(doc.page_count):
                    page_number = index + 1
                    if progress_callback:
                        progress_callback("Rendering pages", index, doc.page_count)
                    page = doc.load_page(index)
                    pixmap = page.get_pixmap(matrix=matrix, alpha=False)
                    filename = page_image_name(page_number, doc.page_count, image_format)
                    output = pages_dir / filename

                    if image_format == "png":
                        pixmap.save(str(output))
                    else:
                        pixmap.save(str(output), jpg_quality=config.jpeg_quality)

                    assets.append(
                        PageAsset(
                            page_number=page_number,
                            relative_path=f"pages/{filename}",
                            width_px=pixmap.width,
                            height_px=pixmap.height,
                        )
                    )
                    if progress_callback:
                        progress_callback("Rendering pages", page_number, doc.page_count)
        except Exception as exc:
            raise RenderingError(f"Could not render PDF pages: {exc}") from exc

        return assets
