from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class PdfPageInfo:
    number: int
    width_pt: float
    height_pt: float


@dataclass(frozen=True)
class PdfInfo:
    source_path: Path
    filename: str
    title: str
    metadata_title: str | None
    author: str | None
    subject: str | None
    pdf_version: str | None
    page_count: int
    pages: tuple[PdfPageInfo, ...]
    encrypted: bool

    @property
    def width_pt(self) -> float:
        return self.pages[0].width_pt

    @property
    def height_pt(self) -> float:
        return self.pages[0].height_pt

    @property
    def orientation(self) -> str:
        if self.width_pt > self.height_pt:
            return "landscape"
        if self.height_pt > self.width_pt:
            return "portrait"
        return "square"


@dataclass(frozen=True)
class PageAsset:
    page_number: int
    relative_path: str
    width_px: int
    height_px: int


@dataclass
class ValidationResult:
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class ConversionResult:
    success: bool
    source_filename: str
    title: str
    page_count: int
    output_path: Path
    zip_size_bytes: int
    validation: ValidationResult
    warnings: list[str] = field(default_factory=list)
    build_dir: Path | None = None
