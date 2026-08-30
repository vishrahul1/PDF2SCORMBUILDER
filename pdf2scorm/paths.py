from __future__ import annotations

import re
from pathlib import Path

from .errors import ConfigError


_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_stem(value: str, fallback: str = "course") -> str:
    stem = Path(value).stem if value else ""
    cleaned = _SAFE_NAME_RE.sub("_", stem.strip()).strip("._-")
    return cleaned or fallback


def ensure_pdf_path(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    if not resolved.exists():
        raise ConfigError(f"Input PDF does not exist: {resolved}")
    if not resolved.is_file():
        raise ConfigError(f"Input path is not a file: {resolved}")
    if resolved.suffix.lower() != ".pdf":
        raise ConfigError("Input file must have a .pdf extension.")
    return resolved


def ensure_output_zip_path(path: str | Path, source_pdf: Path | None = None) -> Path:
    if path:
        output = Path(path).expanduser().resolve()
    elif source_pdf:
        output = source_pdf.with_name(f"{sanitize_stem(source_pdf.name)}_scorm12_flipbook.zip").resolve()
    else:
        raise ConfigError("An output path is required.")

    if output.suffix.lower() != ".zip":
        output = output.with_suffix(".zip")
    output.parent.mkdir(parents=True, exist_ok=True)
    return next_available_path(output)


def next_available_path(path: Path) -> Path:
    if not path.exists():
        return path
    for version in range(2, 1000):
        candidate = path.with_name(f"{path.stem}_v{version}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise ConfigError(f"Could not find available output filename for {path}")


def safe_zip_member(path: Path, root: Path) -> str:
    rel = path.relative_to(root).as_posix()
    parts = rel.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise ConfigError(f"Unsafe ZIP member path: {rel}")
    return rel


def page_image_name(page_number: int, page_count: int, image_format: str) -> str:
    padding = max(3, len(str(page_count)))
    return f"page-{page_number:0{padding}d}.{image_format.lower()}"
