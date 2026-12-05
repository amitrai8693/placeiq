"""add_password_history_table

Revision ID: c2d9a1e4b801
Revises: f5489a705a95
Create Date: 2026-12-05 23:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c2d9a1e4b801"
down_revision: Union[str, None] = "f5489a705a95"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "password_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("password_history", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_password_history_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_password_history_user_id"), ["user_id"], unique=False)
        batch_op.create_index(
            "ix_password_history_user_created",
            ["user_id", "created_at"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("password_history", schema=None) as batch_op:
        batch_op.drop_index("ix_password_history_user_created")
        batch_op.drop_index(batch_op.f("ix_password_history_user_id"))
        batch_op.drop_index(batch_op.f("ix_password_history_id"))
    op.drop_table("password_history")
