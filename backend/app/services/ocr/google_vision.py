import base64
import re

import httpx

from app.core.config import settings
from app.services.ocr.base import (
    OcrConfigurationError,
    OcrExtractedData,
    OcrProviderError,
)

GOOGLE_VISION_URL = "https://vision.googleapis.com/v1/images:annotate"

_TRACKING_PATTERN = re.compile(
    r"(?:resi|awb|no\.?\s*resi|tracking|waybill)[:\s#-]*([A-Z0-9-]{6,32})",
    re.IGNORECASE,
)
_RECIPIENT_PATTERN = re.compile(
    r"(?:penerima|kepada|to|recipient)[:\s]+(.+)", re.IGNORECASE
)
_ADDRESS_PATTERN = re.compile(
    r"(?:alamat|address|jl\.|jalan)[:\s]*(.+)", re.IGNORECASE
)


def parse_receipt_text(raw_text: str) -> tuple[str | None, str | None, str | None]:
    """Best-effort heuristic extraction of recipient, tracking number, and address."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    tracking_number: str | None = None
    recipient_name: str | None = None
    address_parts: list[str] = []

    for line in lines:
        if tracking_number is None:
            m_track = _TRACKING_PATTERN.search(line)
            if m_track:
                tracking_number = m_track.group(1).strip()
                continue
        if recipient_name is None:
            m_rec = _RECIPIENT_PATTERN.search(line)
            if m_rec:
                recipient_name = m_rec.group(1).strip()
                continue
        m_addr = _ADDRESS_PATTERN.search(line)
        if m_addr:
            address_parts.append(m_addr.group(1).strip())
        elif recipient_name is not None and len(address_parts) < 3:
            address_parts.append(line)

    address_text = ", ".join(address_parts) if address_parts else None
    return recipient_name, tracking_number, address_text


class GoogleVisionOcrAdapter:
    """Thin adapter for Google Cloud Vision TEXT_DETECTION."""

    provider_name = "google_vision"

    def __init__(
        self,
        api_key: str | None = None,
        timeout_seconds: float | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = (
            api_key
            if api_key is not None
            else settings.google_cloud_vision_api_key
        )
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.ocr_timeout_seconds
        )
        self._client = client

    def extract_receipt(self, image_bytes: bytes, content_type: str) -> OcrExtractedData:
        if not self.api_key:
            raise OcrConfigurationError(
                "GOOGLE_CLOUD_VISION_API_KEY is not configured in backend environment"
            )

        encoded = base64.b64encode(image_bytes).decode("ascii")
        body = {
            "requests": [
                {
                    "image": {"content": encoded},
                    "features": [{"type": "TEXT_DETECTION"}],
                }
            ]
        }

        try:
            if self._client is not None:
                response = self._client.post(
                    GOOGLE_VISION_URL,
                    params={"key": self.api_key},
                    json=body,
                    timeout=self.timeout_seconds,
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    response = client.post(
                        GOOGLE_VISION_URL, params={"key": self.api_key}, json=body
                    )
            response.raise_for_status()
            payload = response.json()
        except httpx.TimeoutException as exc:
            raise OcrProviderError("OCR provider timed out") from exc
        except httpx.HTTPError as exc:
            raise OcrProviderError(
                f"OCR provider HTTP error: {exc.__class__.__name__}"
            ) from exc

        responses = payload.get("responses") or []
        if not responses:
            raise OcrProviderError("Empty response from OCR provider")
        first = responses[0]
        if "error" in first:
            raise OcrProviderError(first["error"].get("message", "OCR provider error"))

        raw_text = (
            first.get("fullTextAnnotation", {}).get("text")
            or (
                first["textAnnotations"][0]["description"]
                if first.get("textAnnotations")
                else ""
            )
        )
        recipient_name, tracking_number, address_text = parse_receipt_text(raw_text)
        return OcrExtractedData(
            provider=self.provider_name,
            raw_text=raw_text,
            recipient_name=recipient_name,
            tracking_number=tracking_number,
            address_text=address_text,
        )
