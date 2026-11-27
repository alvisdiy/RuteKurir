import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.geo import extract_lat_lng

DeliveryStatus = Literal["pending", "delivered", "failed"]
PackageSource = Literal["manual", "bulk", "csv", "ocr"]


class PackageCreate(BaseModel):
    recipient_name: str = Field(..., min_length=1, max_length=200)
    tracking_number: str | None = Field(default=None, max_length=100)
    address_text: str = Field(..., min_length=1)
    source: PackageSource = "manual"

    @field_validator("recipient_name", "address_text")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @field_validator("tracking_number")
    @classmethod
    def normalize_tracking_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class BulkPackageCreate(BaseModel):
    items: list[PackageCreate] = Field(..., min_length=1, max_length=200)


class PackageStatusUpdate(BaseModel):
    delivery_status: Literal["delivered", "failed"]
    failure_note: str | None = None

    @field_validator("failure_note")
    @classmethod
    def normalize_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class PackageUpdate(BaseModel):
    recipient_name: str | None = Field(default=None, min_length=1, max_length=200)
    tracking_number: str | None = Field(default=None, max_length=100)
    address_text: str | None = Field(default=None, min_length=1)
    delivery_status: DeliveryStatus | None = None
    failure_note: str | None = None

    @field_validator("recipient_name", "address_text")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @field_validator("tracking_number", "failure_note")
    @classmethod
    def normalize_optional_nullable_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class PackageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    manifest_id: uuid.UUID
    delivery_stop_id: uuid.UUID | None
    recipient_name: str
    tracking_number: str | None
    address_text: str
    normalized_address: str | None
    latitude: float | None = None
    longitude: float | None = None
    delivery_status: DeliveryStatus
    failure_note: str | None
    source: PackageSource
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_orm_model(cls, package: object) -> "PackageRead":
        lat, lng = extract_lat_lng(getattr(package, "location", None))
        return cls(
            id=getattr(package, "id"),
            manifest_id=getattr(package, "manifest_id"),
            delivery_stop_id=getattr(package, "delivery_stop_id"),
            recipient_name=getattr(package, "recipient_name"),
            tracking_number=getattr(package, "tracking_number"),
            address_text=getattr(package, "address_text"),
            normalized_address=getattr(package, "normalized_address"),
            latitude=lat,
            longitude=lng,
            delivery_status=getattr(package, "delivery_status"),
            failure_note=getattr(package, "failure_note"),
            source=getattr(package, "source"),
            created_at=getattr(package, "created_at"),
            updated_at=getattr(package, "updated_at"),
        )
