class Pdf2ScormError(Exception):
    """Base error for expected conversion failures."""


class ConfigError(Pdf2ScormError):
    """Raised when conversion configuration is invalid."""


class PdfInspectionError(Pdf2ScormError):
    """Raised when a PDF cannot be inspected or is unsupported."""


class RenderingError(Pdf2ScormError):
    """Raised when page rendering fails."""


class ValidationError(Pdf2ScormError):
    """Raised when package validation fails."""
