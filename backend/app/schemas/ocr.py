import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class OcrJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    manifest_id: uuid.UUID
    status: Literal["queued", "processing", "completed", "failed"]
    extracted_payload: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
