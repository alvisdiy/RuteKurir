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


def _box_bounds(box: Any) -> tuple[float, float, float, float]:
    xs = [float(point[0]) for point in box]
    ys = [float(point[1]) for point in box]
    return min(xs), min(ys), max(xs), max(ys)


def lines_from_rapidocr_result(result: Any) -> list[str]:
    """Normalise a RapidOCR result into text lines in reading order.

    RapidOCR returns a list of [box, text, score] entries where box is
    four [x, y] corner points. A plain top-to-bottom sort interleaves
    the two columns of marketplace shipping labels (Penerima | Pengirim)
    line by line, which scrambles the text the parser sees. So lines are
    grouped into horizontal bands separated by full-width lines; inside
    a band, when both halves of the page hold several vertically
    overlapping lines, the left column is emitted before the right one.
    Single-column receipts keep the plain top-to-bottom order.
    """
    if not result:
        return []
    entries: list[dict[str, Any]] = []
    for item in result:
        try:
            box, text = item[0], str(item[1]).strip()
        except (IndexError, TypeError):
            continue
        if not text:
            continue
        try:
            left, top, right, bottom = _box_bounds(box)
        except (TypeError, ValueError, IndexError):
            left, top, right, bottom = 0.0, 0.0, 0.0, 0.0
        entries.append(
            {"left": left, "top": top, "right": right, "bottom": bottom, "text": text}
        )
    if not entries:
        return []

    page_left = min(e["left"] for e in entries)
    page_right = max(e["right"] for e in entries)
    page_width = max(page_right - page_left, 1.0)
    split_x = (page_left + page_right) / 2

    def by_position(e: dict[str, Any]) -> tuple[float, float]:
        return (e["top"], e["left"])

    ordered: list[dict[str, Any]] = []
    band: list[dict[str, Any]] = []

    def flush_band() -> None:
        if not band:
            return
        left_col = [e for e in band if (e["left"] + e["right"]) / 2 < split_x]
        right_col = [e for e in band if (e["left"] + e["right"]) / 2 >= split_x]
        two_columns = False
        if len(left_col) >= 2 and len(right_col) >= 2:
            left_span = (min(e["top"] for e in left_col), max(e["bottom"] for e in left_col))
            right_span = (min(e["top"] for e in right_col), max(e["bottom"] for e in right_col))
            two_columns = left_span[0] < right_span[1] and right_span[0] < left_span[1]
        if two_columns:
            ordered.extend(sorted(left_col, key=by_position))
            ordered.extend(sorted(right_col, key=by_position))
        else:
            ordered.extend(sorted(band, key=by_position))
        band.clear()

    for entry in sorted(entries, key=by_position):
        if entry["right"] - entry["left"] >= 0.6 * page_width:
            flush_band()
            ordered.append(entry)
        else:
            band.append(entry)
    flush_band()
    return [e["text"] for e in ordered]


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
