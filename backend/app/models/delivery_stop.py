import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.manifest import Manifest
    from app.models.package import Package


class DeliveryStop(Base):
    """Grouped delivery destination within a manifest."""

    __tablename__ = "delivery_stops"
    __table_args__ = (
        CheckConstraint(
            "stop_status IN ('pending', 'in_progress', 'completed', 'failed')",
            name="ck_delivery_stops_status",
        ),
        UniqueConstraint(
            "manifest_id", "address_key", name="uq_delivery_stops_manifest_address_key"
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
    address_key: Mapped[str] = mapped_column(String(255), nullable=False)
    address_text: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[Any | None] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326), nullable=True
    )
    stop_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    manifest: Mapped["Manifest"] = relationship(back_populates="delivery_stops")
    packages: Mapped[list["Package"]] = relationship(back_populates="delivery_stop")
