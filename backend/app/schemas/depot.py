import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.geo import extract_lat_lng


class DepotBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    address: str = Field(..., min_length=1)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)

    @field_validator("name", "address")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @model_validator(mode="after")
    def validate_coordinates_pair(self) -> "DepotBase":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together")
        return self


class DepotCreate(DepotBase):
    pass


class DepotUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    address: str | None = Field(default=None, min_length=1)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)

    @field_validator("name", "address")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace")
        return stripped

    @model_validator(mode="after")
    def validate_coordinates_pair(self) -> "DepotUpdate":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Both latitude and longitude must be provided together")
        return self


class DepotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    address: str
    latitude: float | None = None
    longitude: float | None = None
    created_at: datetime

    @classmethod
    def from_orm_model(cls, depot: object) -> "DepotRead":
        lat, lng = extract_lat_lng(getattr(depot, "location", None))
        return cls(
            id=getattr(depot, "id"),
            user_id=getattr(depot, "user_id"),
            name=getattr(depot, "name"),
            address=getattr(depot, "address"),
            latitude=lat,
            longitude=lng,
            created_at=getattr(depot, "created_at"),
        )
