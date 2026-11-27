import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.delivery_stop import DeliveryStop
    from app.models.depot import Depot
    from app.models.ocr_job import OcrJob
    from app.models.package import Package
    from app.models.route import RouteVersion
    from app.models.user import User


class Manifest(Base):
    """Daily delivery manifest owned by a user."""

    __tablename__ = "manifests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'ready', 'active', 'completed')",
            name="ck_manifests_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    depot_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("depots.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    manifest_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", server_default="draft"
    )
    return_to_depot: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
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

    user: Mapped["User"] = relationship(back_populates="manifests")
    depot: Mapped["Depot | None"] = relationship(back_populates="manifests")
    packages: Mapped[list["Package"]] = relationship(
        back_populates="manifest", cascade="all, delete-orphan"
    )
    delivery_stops: Mapped[list["DeliveryStop"]] = relationship(
        back_populates="manifest", cascade="all, delete-orphan"
    )
    route_versions: Mapped[list["RouteVersion"]] = relationship(
        back_populates="manifest", cascade="all, delete-orphan"
    )
    ocr_jobs: Mapped[list["OcrJob"]] = relationship(
        back_populates="manifest", cascade="all, delete-orphan"
    )
