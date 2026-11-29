from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.manifests import get_owned_manifest
from app.core.config import settings
from app.core.database import get_db
from app.models.manifest import Manifest
from app.models.ocr_job import OcrJob
from app.models.user import User
from app.schemas.ocr import OcrJobRead
from app.services.ocr import (
    GoogleVisionOcrAdapter,
    OcrAdapter,
    OcrConfigurationError,
    OcrProviderError,
    RapidOcrAdapter,
)

router = APIRouter(tags=["ocr"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def get_ocr_adapter() -> OcrAdapter:
    if settings.ocr_provider.strip().lower() == "google":
        return GoogleVisionOcrAdapter()
    return RapidOcrAdapter()


@router.post(
    "/api/manifests/{manifest_id}/ocr",
    response_model=OcrJobRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_receipt_for_ocr(
    manifest_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    ocr_adapter: OcrAdapter = Depends(get_ocr_adapter),
) -> OcrJob:
    get_owned_manifest(db, manifest_id, current_user.id)

    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image type. Allowed: image/jpeg, image/png, image/webp",
        )

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image is empty"
        )
    if len(image_bytes) > settings.ocr_max_file_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Receipt image exceeds maximum allowed size",
        )

    ext = ".jpg" if "jpeg" in content_type else (".png" if "png" in content_type else ".webp")
    storage_key = f"{manifest_id}/{uuid.uuid4()}{ext}"
    upload_path = Path(settings.ocr_upload_dir) / storage_key
    upload_path.parent.mkdir(parents=True, exist_ok=True)
    upload_path.write_bytes(image_bytes)

    job = OcrJob(
        manifest_id=manifest_id,
        status="processing",
        image_storage_key=storage_key,
    )
    db.add(job)
    db.flush()

    try:
        extracted = ocr_adapter.extract_receipt(image_bytes, content_type)
        job.status = "completed"
        job.extracted_payload = {
            "provider": extracted.provider,
            "raw_text": extracted.raw_text,
            "recipient_name": extracted.recipient_name,
            "tracking_number": extracted.tracking_number,
            "address_text": extracted.address_text,
        }
    except OcrConfigurationError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except OcrProviderError as exc:
        job.status = "failed"
        job.error_message = str(exc)

    db.commit()
    db.refresh(job)
    return job


@router.get("/api/ocr-jobs/{job_id}", response_model=OcrJobRead)
def get_ocr_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OcrJob:
    job = db.scalar(
        select(OcrJob)
        .join(Manifest, OcrJob.manifest_id == Manifest.id)
        .where(OcrJob.id == job_id, Manifest.user_id == current_user.id)
    )
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="OCR job not found"
        )
    return job
