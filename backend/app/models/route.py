import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.delivery_stop import DeliveryStop
    from app.models.manifest import Manifest


class RouteVersion(Base):
    """Versioned optimized route for a manifest."""

    __tablename__ = "route_versions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('current', 'superseded')",
            name="ck_route_versions_status",
        ),
        UniqueConstraint(
            "manifest_id", "version_number", name="uq_route_versions_manifest_ver"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    manifest_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("manifests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="current", server_default="current"
    )
    departure_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    total_duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider: Mapped[str | None] = mapped_column(String(60), nullable=True)
    traffic_aware: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    manifest: Mapped["Manifest"] = relationship(back_populates="route_versions")
    route_stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route_version",
        cascade="all, delete-orphan",
        order_by="RouteStop.sequence_number",
    )


class RouteStop(Base):
    """Ordered stop entry within a RouteVersion."""

    __tablename__ = "route_stops"
    __table_args__ = (
        UniqueConstraint(
            "route_version_id",
            "sequence_number",
            name="uq_route_stops_version_sequence",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    route_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("route_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    delivery_stop_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("delivery_stops.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_duration_seconds: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    route_version: Mapped["RouteVersion"] = relationship(back_populates="route_stops")
    delivery_stop: Mapped["DeliveryStop | None"] = relationship()
