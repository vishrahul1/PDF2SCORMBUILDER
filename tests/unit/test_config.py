from pathlib import Path

import pytest

from pdf2scorm.config import ConversionConfig
from pdf2scorm.errors import ConfigError


def test_default_config_is_valid():
    config = ConversionConfig().validated()

    assert config.dpi == 144
    assert config.jpeg_quality == 88
    assert config.completion_threshold == 100
    assert config.desktop_view_mode == "auto"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("dpi", 95),
        ("dpi", 301),
        ("jpeg_quality", 0),
        ("jpeg_quality", 101),
        ("completion_threshold", 0),
        ("completion_threshold", 101),
        ("watermark_transparency_percent", -1),
        ("watermark_transparency_percent", 101),
    ],
)
def test_invalid_numeric_config_values_raise(field, value):
    config = ConversionConfig(**{field: value})

    with pytest.raises(ConfigError):
        config.validated()


def test_missing_watermark_raises():
    config = ConversionConfig(watermark_path=Path("missing.png"))

    with pytest.raises(ConfigError):
        config.validated()
