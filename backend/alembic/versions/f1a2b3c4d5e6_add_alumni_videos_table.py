"""add_alumni_videos_table

Revision ID: f1a2b3c4d5e6
Revises: e7a4b9c12041
Create Date: 2026-12-06 12:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, None] = "e7a4b9c12041"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "alumni_videos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("alumni_name", sa.String(length=160), nullable=False),
        sa.Column("batch_label", sa.String(length=64), nullable=False),
        sa.Column("current_company", sa.String(length=200), nullable=False),
        sa.Column("current_designation", sa.String(length=200), nullable=False),
        sa.Column("video_type", sa.String(length=32), nullable=False),
        sa.Column("video_url", sa.String(length=600), nullable=False),
        sa.Column("poster_url", sa.String(length=600), nullable=False),
        sa.Column("background_image_url", sa.String(length=600), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("is_featured", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("source_title", sa.String(length=255), nullable=False),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("alumni_videos", schema=None) as batch_op:
        batch_op.create_index("ix_alumni_videos_id", ["id"], unique=False)
        batch_op.create_index("ix_alumni_videos_alumni_name", ["alumni_name"], unique=False)
        batch_op.create_index("ix_alumni_videos_display_order", ["display_order"], unique=False)
        batch_op.create_index("ix_alumni_videos_is_featured", ["is_featured"], unique=False)
        batch_op.create_index("ix_alumni_videos_is_active", ["is_active"], unique=False)


def downgrade() -> None:
    op.drop_table("alumni_videos")
