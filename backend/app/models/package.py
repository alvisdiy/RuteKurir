import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from geoalchemy2 import Geometry
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.delivery_stop import DeliveryStop
    from app.models.manifest import Manifest


class Package(Base):
    """Individual courier package belonging to a manifest and optionally a stop."""

    __tablename__ = "packages"
    __table_args__ = (
        CheckConstraint(
            "delivery_status IN ('pending', 'delivered', 'failed')",
            name="ck_packages_delivery_status",
        ),
        CheckConstraint(
            "source IN ('manual', 'bulk', 'csv', 'ocr')",
            name="ck_packages_source",
        ),
        Index(
            "uq_packages_manifest_tracking_number",
            "manifest_id",
            "tracking_number",
            unique=True,
            postgresql_where=text("tracking_number IS NOT NULL"),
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
    delivery_stop_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("delivery_stops.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    recipient_name: Mapped[str] = mapped_column(String(200), nullable=False)
    tracking_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[Any | None] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326), nullable=True
    )
    delivery_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    failure_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="manual", server_default="manual"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    manifest: Mapped["Manifest"] = relationship(back_populates="packages")
    delivery_stop: Mapped["DeliveryStop | None"] = relationship(
        back_populates="packages"
    )
