import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class OptimizeRouteRequest(BaseModel):
    departure_at: datetime | None = None


class RouteStopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    delivery_stop_id: uuid.UUID | None
    sequence_number: int
    estimated_duration_seconds: int | None
    is_depot: bool
    address_text: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    stop_status: str | None = None


class RouteVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    manifest_id: uuid.UUID
    version_number: int
    status: Literal["current", "superseded"]
    departure_at: datetime
    total_duration_seconds: int | None
    provider: str | None
    traffic_aware: bool
    created_at: datetime
    stops: list[RouteStopRead]


class ManifestSummaryRead(BaseModel):
    manifest_id: uuid.UUID
    manifest_status: str
    total_packages: int
    pending_packages: int
    delivered_packages: int
    failed_packages: int
    total_stops: int
    completed_stops: int
    active_route_version: int | None = None
    total_duration_seconds: int | None = None
