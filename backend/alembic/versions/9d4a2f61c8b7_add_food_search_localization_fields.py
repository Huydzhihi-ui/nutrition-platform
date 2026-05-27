"""add food search localization fields

Revision ID: 9d4a2f61c8b7
Revises: 33f8cc5f4ea6
Create Date: 2026-05-13 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9d4a2f61c8b7'
down_revision: Union[str, None] = '33f8cc5f4ea6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('foods', sa.Column('food_name_en', sa.String(length=500), nullable=True))
    op.add_column('foods', sa.Column('search_aliases', sa.Text(), nullable=True))
    op.create_index(op.f('ix_foods_food_name_en'), 'foods', ['food_name_en'], unique=False)
    op.create_index(
        'ix_foods_name_en_trgm',
        'foods',
        ['food_name_en'],
        unique=False,
        postgresql_using='gin',
        postgresql_ops={'food_name_en': 'gin_trgm_ops'},
    )
    op.create_index(
        'ix_foods_search_aliases_trgm',
        'foods',
        ['search_aliases'],
        unique=False,
        postgresql_using='gin',
        postgresql_ops={'search_aliases': 'gin_trgm_ops'},
    )


def downgrade() -> None:
    op.drop_index('ix_foods_search_aliases_trgm', table_name='foods', postgresql_using='gin', postgresql_ops={'search_aliases': 'gin_trgm_ops'})
    op.drop_index('ix_foods_name_en_trgm', table_name='foods', postgresql_using='gin', postgresql_ops={'food_name_en': 'gin_trgm_ops'})
    op.drop_index(op.f('ix_foods_food_name_en'), table_name='foods')
    op.drop_column('foods', 'search_aliases')
    op.drop_column('foods', 'food_name_en')
