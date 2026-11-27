from dataclasses import dataclass
from typing import Protocol


class OcrConfigurationError(RuntimeError):
    """Raised when the OCR provider is not configured."""


class OcrProviderError(RuntimeError):
    """Raised when the OCR provider fails or times out."""


@dataclass(frozen=True)
class OcrExtractedData:
    provider: str
    raw_text: str
    recipient_name: str | None
    tracking_number: str | None
    address_text: str | None


class OcrAdapter(Protocol):
    """Provider-agnostic interface for receipt OCR extraction."""

    def extract_receipt(self, image_bytes: bytes, content_type: str) -> OcrExtractedData:
        """Extract text and structured fields from a receipt image."""
        ...
