"""add food ratings

Revision ID: b4f2a6d8c901
Revises: 9d4a2f61c8b7
Create Date: 2026-05-14 19:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b4f2a6d8c901"
down_revision: Union[str, None] = "9d4a2f61c8b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "food_ratings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("food_id", sa.Integer(), nullable=True),
        sa.Column("meal_log_id", sa.Integer(), nullable=True),
        sa.Column("food_name_snapshot", sa.String(length=500), nullable=False),
        sa.Column("calories", sa.Float(), nullable=False),
        sa.Column("protein_g", sa.Float(), nullable=False),
        sa.Column("fat_g", sa.Float(), nullable=False),
        sa.Column("net_carbs_g", sa.Float(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_food_ratings_rating_range"),
        sa.ForeignKeyConstraint(["food_id"], ["foods.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["meal_log_id"], ["meal_logs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "meal_log_id", name="uq_food_rating_user_meal_log"),
    )
    op.create_index(op.f("ix_food_ratings_food_id"), "food_ratings", ["food_id"], unique=False)
    op.create_index(op.f("ix_food_ratings_meal_log_id"), "food_ratings", ["meal_log_id"], unique=False)
    op.create_index(op.f("ix_food_ratings_user_id"), "food_ratings", ["user_id"], unique=False)
    op.create_index("ix_food_ratings_created_at", "food_ratings", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_food_ratings_created_at", table_name="food_ratings")
    op.drop_index(op.f("ix_food_ratings_user_id"), table_name="food_ratings")
    op.drop_index(op.f("ix_food_ratings_meal_log_id"), table_name="food_ratings")
    op.drop_index(op.f("ix_food_ratings_food_id"), table_name="food_ratings")
    op.drop_table("food_ratings")
