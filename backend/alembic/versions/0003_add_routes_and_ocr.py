"""Add route_versions, route_stops, and ocr_jobs tables

Revision ID: 0003_add_routes_and_ocr
Revises: 0002_create_core_tables
Create Date: 2026-11-27

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003_add_routes_and_ocr"
down_revision: Union[str, None] = "0002_create_core_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "route_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("manifest_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="current", nullable=False
        ),
        sa.Column("departure_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_duration_seconds", sa.Integer(), nullable=True),
        sa.Column("provider", sa.String(length=60), nullable=True),
        sa.Column(
            "traffic_aware",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('current', 'superseded')", name="ck_route_versions_status"
        ),
        sa.ForeignKeyConstraint(["manifest_id"], ["manifests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "manifest_id", "version_number", name="uq_route_versions_manifest_ver"
        ),
    )
    op.create_index(
        "ix_route_versions_manifest_id", "route_versions", ["manifest_id"], unique=False
    )

    op.create_table(
        "route_stops",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("route_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("delivery_stop_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("estimated_duration_seconds", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["delivery_stop_id"], ["delivery_stops.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["route_version_id"], ["route_versions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "route_version_id", "sequence_number", name="uq_route_stops_version_sequence"
        ),
    )
    op.create_index(
        "ix_route_stops_route_version_id",
        "route_stops",
        ["route_version_id"],
        unique=False,
    )
    op.create_index(
        "ix_route_stops_delivery_stop_id",
        "route_stops",
        ["delivery_stop_id"],
        unique=False,
    )

    op.create_table(
        "ocr_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("manifest_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default="queued", nullable=False
        ),
        sa.Column("image_storage_key", sa.String(length=255), nullable=False),
        sa.Column("extracted_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'processing', 'completed', 'failed')",
            name="ck_ocr_jobs_status",
        ),
        sa.ForeignKeyConstraint(["manifest_id"], ["manifests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ocr_jobs_manifest_id", "ocr_jobs", ["manifest_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ocr_jobs_manifest_id", table_name="ocr_jobs")
    op.drop_table("ocr_jobs")

    op.drop_index("ix_route_stops_delivery_stop_id", table_name="route_stops")
    op.drop_index("ix_route_stops_route_version_id", table_name="route_stops")
    op.drop_table("route_stops")

    op.drop_index("ix_route_versions_manifest_id", table_name="route_versions")
    op.drop_table("route_versions")
