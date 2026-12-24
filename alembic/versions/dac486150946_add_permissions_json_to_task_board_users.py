"""add permissions json to task_board_users

Revision ID: dac486150946
Revises: 7bc42eed93ed
Create Date: 2026-11-23 16:00:53.088442

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'dac486150946'
down_revision: Union[str, Sequence[str], None] = '7bc42eed93ed'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "task_board_users",
        sa.Column(
            "permissions",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("task_board_users", "permissions")
