"""add saved weekly menus

Revision ID: c98f2ad30f75
Revises: b4f2a6d8c901
Create Date: 2026-05-21 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c98f2ad30f75"
down_revision: Union[str, None] = "b4f2a6d8c901"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "saved_weekly_menus",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("target_cal", sa.Float(), nullable=False),
        sa.Column("blocked_unsafe_count", sa.Integer(), nullable=False),
        sa.Column("menu_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_saved_weekly_menus_user_id"), "saved_weekly_menus", ["user_id"], unique=False)
    op.create_index(op.f("ix_saved_weekly_menus_week_start"), "saved_weekly_menus", ["week_start"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_saved_weekly_menus_week_start"), table_name="saved_weekly_menus")
    op.drop_index(op.f("ix_saved_weekly_menus_user_id"), table_name="saved_weekly_menus")
    op.drop_table("saved_weekly_menus")
