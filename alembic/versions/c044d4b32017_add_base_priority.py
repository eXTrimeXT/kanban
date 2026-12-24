"""add base priority

Revision ID: c044d4b32017
Revises: e71de1d697e6
Create Date: 2026-10-20 10:24:47.045429

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c044d4b32017'
down_revision: Union[str, Sequence[str], None] = 'e71de1d697e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
