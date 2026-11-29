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

# Marketplace shipping labels (Shopee/Tokopedia/Toco style) print a
# two-column Penerima | Pengirim block where the fields live on their
# own lines: a bare "Penerima:" header, then "Nama: ...", then
# "Alamat lengkap: ..." plus continuation lines, then a phone line.
_RECIPIENT_HEADER = re.compile(r"^(?:penerima|kepada|recipient)\s*:?\s*$", re.IGNORECASE)
_SENDER_HEADER = re.compile(r"^(?:pengirim|sender)\s*:?\s*$", re.IGNORECASE)
_NAME_PATTERN = re.compile(r"^(?:nama|name)\s*[:\s]+(.+)$", re.IGNORECASE)
_ADDRESS_LABEL_PATTERN = re.compile(
    r"^alamat\s*(?:lengkap)?\s*[:\s]*(.*)$", re.IGNORECASE
)
_PHONE_PATTERN = re.compile(
    r"^(?:nomor\s*telepon|no\.?\s*(?:telepon|telp|hp)|telepon|phone)\b", re.IGNORECASE
)
_SECTION_END_PATTERN = re.compile(r"^detail\s*produk\b", re.IGNORECASE)
# Connote printed under a barcode without any "Resi:" label, e.g.
# "TOCO250911210859" or a 15-digit numeric JNE connote.
_BARCODE_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{9,31}$")


def _looks_like_barcode_token(line: str) -> bool:
    if not _BARCODE_TOKEN_PATTERN.match(line):
        return False
    digits = sum(ch.isdigit() for ch in line)
    has_letter = any(ch.isalpha() for ch in line)
    return digits >= 8 and (has_letter or digits >= 12)


def _join_address(parts: list[str]) -> str | None:
    cleaned = [part.strip().rstrip(",").strip() for part in parts]
    cleaned = [part for part in cleaned if part]
    return ", ".join(cleaned) if cleaned else None


def parse_receipt_text(raw_text: str) -> tuple[str | None, str | None, str | None]:
    """Best-effort heuristic extraction of recipient, tracking number, and address.

    Handles two layouts: classic single-column receipts ("Penerima: X",
    "No. Resi: Y", "Alamat: Z" on single lines) and two-column
    marketplace labels where Penerima/Pengirim are section headers and
    the recipient fields sit on Nama / Alamat lengkap lines inside the
    Penerima section only (the Pengirim section is never mined, so the
    sender's name and address cannot leak into the result).
    """
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    tracking_number: str | None = None
    recipient_name: str | None = None
    address_parts: list[str] = []

    section: str | None = None  # None | "recipient" | "sender"
    collecting_address = False

    for line in lines:
        if _RECIPIENT_HEADER.match(line):
            section = "recipient"
            collecting_address = False
            continue
        if _SENDER_HEADER.match(line):
            section = "sender"
            collecting_address = False
            continue
        if _SECTION_END_PATTERN.match(line):
            section = None
            collecting_address = False
            continue

        if tracking_number is None:
            m_track = _TRACKING_PATTERN.search(line)
            if m_track:
                tracking_number = m_track.group(1).strip()
                continue

        if section == "sender":
            continue

        if section == "recipient":
            if _PHONE_PATTERN.match(line):
                collecting_address = False
                continue
            m_name = _NAME_PATTERN.match(line)
            if m_name and recipient_name is None:
                recipient_name = m_name.group(1).strip()
                collecting_address = False
                continue
            m_addr = _ADDRESS_LABEL_PATTERN.match(line)
            if m_addr:
                collecting_address = True
                if m_addr.group(1).strip():
                    address_parts.append(m_addr.group(1).strip())
                continue
            if collecting_address:
                address_parts.append(line)
            continue

        # No section context: classic single-line fields.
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

    if tracking_number is None:
        # Fallback: the connote printed under the barcode has no label.
        # Only scan up to the sender section so a sender phone number or
        # product SKU further down can never be mistaken for it.
        for line in lines:
            if _SENDER_HEADER.match(line):
                break
            if _looks_like_barcode_token(line):
                tracking_number = line
                break

    return recipient_name, tracking_number, _join_address(address_parts)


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
