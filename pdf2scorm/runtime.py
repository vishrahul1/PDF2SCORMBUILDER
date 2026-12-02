from __future__ import annotations

import json
import shutil
from importlib.resources import files
from pathlib import Path

from .config import ConversionConfig
from .models import PageAsset, PdfInfo


class RuntimeBuilder:
    def build(self, package_dir: Path, pdf_info: PdfInfo, pages: list[PageAsset], config: ConversionConfig) -> None:
        self._copy_template_tree(package_dir)
        if config.watermark_path:
            assets_dir = package_dir / "assets"
            assets_dir.mkdir(exist_ok=True)
            shutil.copyfile(config.watermark_path, assets_dir / "watermark.png")

        runtime_config = {
            "title": pdf_info.title,
            "documentId": _document_id(pdf_info),
            "totalPages": pdf_info.page_count,
            "pages": [
                {
                    "number": page.page_number,
                    "src": page.relative_path,
                    "width": page.width_px,
                    "height": page.height_px,
                }
                for page in pages
            ],
            "completionThreshold": config.completion_threshold,
            "desktopViewMode": _desktop_view_mode(config.desktop_view_mode, pages),
            "mobileViewMode": config.mobile_view_mode,
            "animationEnabled": config.animation_enabled,
            "animationDurationMs": config.animation_duration_ms,
            "resumeEnabled": config.resume_enabled,
            "watermark": {
                "enabled": bool(config.watermark_path),
                "src": "assets/watermark.png" if config.watermark_path else "",
                "position": config.watermark_position,
                "widthPercent": config.watermark_width_percent,
                "transparencyPercent": config.watermark_transparency_percent,
                "cover": config.watermark_cover,
            },
        }

        (package_dir / "build.json").write_text(
            json.dumps(
                {
                    "generator": "pdf2scorm",
                    "version": "1.0.0",
                    "source_pages": pdf_info.page_count,
                    "render_dpi": config.dpi,
                    "jpeg_quality": config.jpeg_quality,
                    "completion_threshold": config.completion_threshold,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        index = package_dir / "index.html"
        html = index.read_text(encoding="utf-8")
        html = html.replace("__PDF2SCORM_TITLE__", _html_escape(pdf_info.title))
        config_json = json.dumps(runtime_config, separators=(",", ":")).replace("</", "<\\/")
        html = html.replace("__PDF2SCORM_CONFIG__", config_json)
        index.write_text(html, encoding="utf-8")

    def _copy_template_tree(self, package_dir: Path) -> None:
        template_root = files("pdf2scorm").joinpath("templates")
        self._copy_resources(template_root, package_dir)

    def _copy_resources(self, resource, destination_root: Path, prefix: Path | None = None) -> None:
        prefix = prefix or Path()
        for child in resource.iterdir():
            child_prefix = prefix / child.name
            if child.is_dir():
                self._copy_resources(child, destination_root, child_prefix)
            elif child.is_file():
                destination = destination_root / child_prefix
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(child.read_bytes())


def _document_id(pdf_info: PdfInfo) -> str:
    return f"{pdf_info.source_path.stem}_{pdf_info.page_count}".replace(" ", "_")


def _desktop_view_mode(configured_mode: str, pages: list[PageAsset]) -> str:
    if configured_mode != "auto":
        return configured_mode
    if pages and pages[0].width_px > pages[0].height_px:
        return "single"
    return "spread"


def _html_escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
