import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

ManifestStatus = Literal["draft", "ready", "active", "completed"]


class ManifestCreate(BaseModel):
    depot_id: uuid.UUID | None = None
    manifest_date: date
    status: ManifestStatus = "draft"
    return_to_depot: bool = True


class ManifestUpdate(BaseModel):
    depot_id: uuid.UUID | None = None
    manifest_date: date | None = None
    status: ManifestStatus | None = None
    return_to_depot: bool | None = None


class ManifestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    depot_id: uuid.UUID | None
    manifest_date: date
    status: ManifestStatus
    return_to_depot: bool
    created_at: datetime
    updated_at: datetime
