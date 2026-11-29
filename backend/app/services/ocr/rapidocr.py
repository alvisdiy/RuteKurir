import io
from typing import Any, Callable

from app.services.ocr.base import (
    OcrConfigurationError,
    OcrExtractedData,
    OcrProviderError,
)
from app.services.ocr.google_vision import parse_receipt_text

_engine_singleton: Any = None


def _default_engine_factory() -> Any:
    """Load RapidOCR (ONNX) lazily; the model load is expensive."""
    global _engine_singleton
    if _engine_singleton is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as exc:
            raise OcrConfigurationError(
                "rapidocr-onnxruntime is not installed; run "
                "pip install -r requirements.txt or set OCR_PROVIDER=google"
            ) from exc
        _engine_singleton = RapidOCR()
    return _engine_singleton


def lines_from_rapidocr_result(result: Any) -> list[str]:
    """Normalise a RapidOCR result into text lines, top-to-bottom.

    RapidOCR returns a list of [box, text, score] entries where box is
    four [x, y] corner points. Sorting by the top edge keeps the reading
    order close to the printed receipt.
    """
    if not result:
        return []
    entries = []
    for item in result:
        try:
            box, text = item[0], str(item[1])
        except (IndexError, TypeError):
            continue
        try:
            top = min(float(point[1]) for point in box)
            left = min(float(point[0]) for point in box)
        except (TypeError, ValueError, IndexError):
            top, left = 0.0, 0.0
        entries.append((top, left, text))
    entries.sort(key=lambda e: (e[0], e[1]))
    return [text for _, _, text in entries]


class RapidOcrAdapter:
    """Free, local OCR via RapidOCR (PaddleOCR models on ONNX Runtime).

    No API key, no network, runs on CPU. Chosen over Tesseract because
    it reads photographed, tilted receipts substantially better. The
    same parse_receipt_text heuristic used for Google Vision output
    turns its raw text into recipient / tracking / address fields, and
    the UI still requires courier confirmation before saving.
    """

    provider_name = "rapidocr"

    def __init__(
        self, engine_factory: Callable[[], Any] | None = None
    ) -> None:
        self._engine_factory = engine_factory or _default_engine_factory

    def extract_receipt(self, image_bytes: bytes, content_type: str) -> OcrExtractedData:
        engine = self._engine_factory()
        try:
            from PIL import Image
            import numpy as np

            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            array = np.asarray(image)
        except Exception as exc:
            raise OcrProviderError(f"Could not decode receipt image: {exc}") from exc

        try:
            output = engine(array)
        except Exception as exc:
            raise OcrProviderError(f"RapidOCR failed: {exc}") from exc

        # RapidOCR returns (result, elapse) in recent versions.
        result = output[0] if isinstance(output, tuple) else output
        lines = lines_from_rapidocr_result(result)
        raw_text = "\n".join(lines)
        if not raw_text.strip():
            raise OcrProviderError("RapidOCR found no text in the receipt image")
        recipient_name, tracking_number, address_text = parse_receipt_text(raw_text)
        return OcrExtractedData(
            provider=self.provider_name,
            raw_text=raw_text,
            recipient_name=recipient_name,
            tracking_number=tracking_number,
            address_text=address_text,
        )
