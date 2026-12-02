from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .errors import ConfigError


WATERMARK_POSITIONS = {"center", "top-left", "top-right", "bottom-left", "bottom-right"}
IMAGE_FORMATS = {"jpg", "jpeg", "png"}


@dataclass(frozen=True)
class ConversionConfig:
    title: str | None = None
    completion_threshold: int = 100
    dpi: int = 144
    jpeg_quality: int = 88
    image_format: str = "jpg"
    desktop_view_mode: str = "auto"
    mobile_view_mode: str = "single"
    animation_enabled: bool = True
    animation_duration_ms: int = 500
    resume_enabled: bool = True
    watermark_path: Path | None = None
    watermark_position: str = "center"
    watermark_width_percent: int = 25
    watermark_transparency_percent: int = 90
    watermark_cover: bool = True
    preserve_build_dir: bool = False
    offline_html: bool = False

    def validated(self) -> "ConversionConfig":
        if not 96 <= self.dpi <= 300:
            raise ConfigError("DPI must be between 96 and 300.")
        if not 1 <= self.jpeg_quality <= 100:
            raise ConfigError("JPEG quality must be between 1 and 100.")
        if not 1 <= self.completion_threshold <= 100:
            raise ConfigError("Completion threshold must be between 1 and 100.")
        fmt = self.image_format.lower()
        if fmt not in IMAGE_FORMATS:
            raise ConfigError("Image format must be jpg, jpeg, or png.")
        if self.watermark_position not in WATERMARK_POSITIONS:
            raise ConfigError(f"Watermark position must be one of: {', '.join(sorted(WATERMARK_POSITIONS))}.")
        if not 1 <= self.watermark_width_percent <= 100:
            raise ConfigError("Watermark width percent must be between 1 and 100.")
        if not 0 <= self.watermark_transparency_percent <= 100:
            raise ConfigError("Watermark transparency percent must be between 0 and 100.")
        if self.desktop_view_mode not in {"auto", "single", "spread"}:
            raise ConfigError("Desktop view mode must be auto, single, or spread.")
        if self.mobile_view_mode != "single":
            raise ConfigError("Mobile view mode must be single.")
        if self.animation_duration_ms < 0:
            raise ConfigError("Animation duration must not be negative.")
        if self.watermark_path is not None:
            watermark = Path(self.watermark_path).expanduser().resolve()
            if not watermark.exists() or not watermark.is_file():
                raise ConfigError(f"Watermark image does not exist: {watermark}")
            return self._replace(image_format=fmt, watermark_path=watermark)
        return self._replace(image_format=fmt)

    def _replace(self, **kwargs: object) -> "ConversionConfig":
        values = self.__dict__.copy()
        values.update(kwargs)
        return ConversionConfig(**values)
