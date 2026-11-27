import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.geo import extract_lat_lng
from app.services.geocoding.base import GeocodingStatus

StopStatus = Literal["pending", "in_progress", "completed", "failed"]


class ValidateAddressesRequest(BaseModel):
    package_ids: list[uuid.UUID] | None = None
    revalidate: bool = False


class GeocodingCandidateRead(BaseModel):
    formatted_address: str
    latitude: float
    longitude: float
    place_id: str | None = None
    location_type: str | None = None


class PackageValidationItem(BaseModel):
    package_id: uuid.UUID
    status: GeocodingStatus
    provider: str
    normalized_address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    candidates: list[GeocodingCandidateRead] = Field(default_factory=list)
    error_message: str | None = None


class DeliveryStopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    manifest_id: uuid.UUID
    address_key: str
    address_text: str
    latitude: float | None = None
    longitude: float | None = None
    stop_status: StopStatus
    package_count: int
    created_at: datetime

    @classmethod
    def from_orm_model(cls, stop: object, package_count: int) -> "DeliveryStopRead":
        lat, lng = extract_lat_lng(getattr(stop, "location", None))
        return cls(
            id=getattr(stop, "id"),
            manifest_id=getattr(stop, "manifest_id"),
            address_key=getattr(stop, "address_key"),
            address_text=getattr(stop, "address_text"),
            latitude=lat,
            longitude=lng,
            stop_status=getattr(stop, "stop_status"),
            package_count=package_count,
            created_at=getattr(stop, "created_at"),
        )


class ValidateAddressesResponse(BaseModel):
    manifest_id: uuid.UUID
    results: list[PackageValidationItem]
    stops: list[DeliveryStopRead]


class ConfirmLocationRequest(BaseModel):
    normalized_address: str = Field(..., min_length=1)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)

    @field_validator("normalized_address")
    @classmethod
    def strip_address(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("normalized_address cannot be empty")
        return stripped
