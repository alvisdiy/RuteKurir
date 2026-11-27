"""Create core tables for users, depots, manifests, delivery_stops, packages

Revision ID: 0002_create_core_tables
Revises: 0001_enable_postgis
Create Date: 2026-11-27

"""
from typing import Sequence, Union

import geoalchemy2
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0002_create_core_tables"
down_revision: Union[str, None] = "0001_enable_postgis"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "depots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column(
            "location",
            geoalchemy2.types.Geometry(
                geometry_type="POINT", srid=4326, from_text="ST_GeomFromEWKT", name="geometry"
            ),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_depots_user_id", "depots", ["user_id"], unique=False)

    op.create_table(
        "manifests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("depot_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("manifest_date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="draft",
            nullable=False,
        ),
        sa.Column(
            "return_to_depot",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'ready', 'active', 'completed')",
            name="ck_manifests_status",
        ),
        sa.ForeignKeyConstraint(["depot_id"], ["depots.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_manifests_user_id", "manifests", ["user_id"], unique=False)
    op.create_index("ix_manifests_depot_id", "manifests", ["depot_id"], unique=False)

    op.create_table(
        "delivery_stops",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("manifest_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("address_key", sa.String(length=255), nullable=False),
        sa.Column("address_text", sa.Text(), nullable=False),
        sa.Column(
            "location",
            geoalchemy2.types.Geometry(
                geometry_type="POINT", srid=4326, from_text="ST_GeomFromEWKT", name="geometry"
            ),
            nullable=True,
        ),
        sa.Column(
            "stop_status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "stop_status IN ('pending', 'in_progress', 'completed', 'failed')",
            name="ck_delivery_stops_status",
        ),
        sa.ForeignKeyConstraint(["manifest_id"], ["manifests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "manifest_id", "address_key", name="uq_delivery_stops_manifest_address_key"
        ),
    )
    op.create_index(
        "ix_delivery_stops_manifest_id", "delivery_stops", ["manifest_id"], unique=False
    )

    op.create_table(
        "packages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("manifest_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("delivery_stop_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("recipient_name", sa.String(length=200), nullable=False),
        sa.Column("tracking_number", sa.String(length=100), nullable=True),
        sa.Column("address_text", sa.Text(), nullable=False),
        sa.Column("normalized_address", sa.Text(), nullable=True),
        sa.Column(
            "location",
            geoalchemy2.types.Geometry(
                geometry_type="POINT", srid=4326, from_text="ST_GeomFromEWKT", name="geometry"
            ),
            nullable=True,
        ),
        sa.Column(
            "delivery_status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
        sa.Column("failure_note", sa.Text(), nullable=True),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default="manual",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "delivery_status IN ('pending', 'delivered', 'failed')",
            name="ck_packages_delivery_status",
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'bulk', 'csv', 'ocr')",
            name="ck_packages_source",
        ),
        sa.ForeignKeyConstraint(
            ["delivery_stop_id"], ["delivery_stops.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["manifest_id"], ["manifests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_packages_manifest_id", "packages", ["manifest_id"], unique=False)
    op.create_index(
        "ix_packages_delivery_stop_id", "packages", ["delivery_stop_id"], unique=False
    )
    op.create_index(
        "uq_packages_manifest_tracking_number",
        "packages",
        ["manifest_id", "tracking_number"],
        unique=True,
        postgresql_where=sa.text("tracking_number IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_packages_manifest_tracking_number", table_name="packages")
    op.drop_index("ix_packages_delivery_stop_id", table_name="packages")
    op.drop_index("ix_packages_manifest_id", table_name="packages")
    op.drop_table("packages")

    op.drop_index("ix_delivery_stops_manifest_id", table_name="delivery_stops")
    op.drop_table("delivery_stops")

    op.drop_index("ix_manifests_depot_id", table_name="manifests")
    op.drop_index("ix_manifests_user_id", table_name="manifests")
    op.drop_table("manifests")

    op.drop_index("ix_depots_user_id", table_name="depots")
    op.drop_table("depots")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
