from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Callable

from .config import ConversionConfig
from .errors import ValidationError
from .inspect import PdfInspector
from .manifest import ManifestGenerator
from .models import ConversionResult
from .package import ZipPackager
from .paths import ensure_output_zip_path, ensure_pdf_path
from .render import PageRenderer
from .runtime import RuntimeBuilder
from .validate import PackageValidator


ProgressCallback = Callable[[str, int, int], None]


class Converter:
    def __init__(self, config: ConversionConfig | None = None) -> None:
        self.config = config or ConversionConfig()

    def convert(
        self,
        source: str | Path,
        output: str | Path | None = None,
        progress_callback: ProgressCallback | None = None,
    ) -> ConversionResult:
        config = self.config.validated()
        source_path = ensure_pdf_path(source)
        output_path = ensure_output_zip_path(output, source_path)
        build_dir = Path(tempfile.mkdtemp(prefix="pdf2scorm_"))
        package_dir = build_dir / "package"
        package_dir.mkdir(parents=True, exist_ok=True)

        try:
            self._progress(progress_callback, "Inspecting PDF", 0, 1)
            pdf_info = PdfInspector().inspect(source_path, config.title)
            self._progress(progress_callback, "Inspecting PDF", 1, 1)
            pages = PageRenderer().render(pdf_info, package_dir, config, progress_callback)
            self._progress(progress_callback, "Building viewer", 0, 1)
            RuntimeBuilder().build(package_dir, pdf_info, pages, config)
            self._progress(progress_callback, "Building viewer", 1, 1)
            if not config.offline_html:
                self._progress(progress_callback, "Creating SCORM manifest", 0, 1)
                ManifestGenerator().generate(package_dir, pdf_info)
                self._progress(progress_callback, "Creating SCORM manifest", 1, 1)
            self._progress(progress_callback, "Validating package", 0, 1)
            validation = PackageValidator().validate(package_dir, pdf_info, require_scorm=not config.offline_html)
            if not validation.passed:
                raise ValidationError("; ".join(validation.errors))
            self._progress(progress_callback, "Validating package", 1, 1)
            self._progress(progress_callback, "Packaging ZIP", 0, 1)
            ZipPackager().package(package_dir, output_path)
            self._progress(progress_callback, "Packaging ZIP", 1, 1)
            return ConversionResult(
                success=True,
                source_filename=pdf_info.filename,
                title=pdf_info.title,
                page_count=pdf_info.page_count,
                output_path=output_path,
                zip_size_bytes=output_path.stat().st_size,
                validation=validation,
                warnings=validation.warnings,
                build_dir=build_dir if config.preserve_build_dir else None,
            )
        except Exception:
            if output_path.exists():
                output_path.unlink()
            raise
        finally:
            if not config.preserve_build_dir:
                shutil.rmtree(build_dir, ignore_errors=True)

    @staticmethod
    def _progress(callback: ProgressCallback | None, message: str, current: int, total: int) -> None:
        if callback:
            callback(message, current, total)
