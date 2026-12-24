"""create task enums

Revision ID: ef74b0465914
Revises: dd9fb307e84f
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'ef74b0465914'
down_revision: Union[str, None] = 'dd9fb307e84f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1) Создаём ENUM-тип
    task_priority_enum = postgresql.ENUM(
        'LOW', 'MEDIUM', 'HIGH', 'CRITICAL',
        name='task_priority_enum',
    )
    task_priority_enum.create(op.get_bind(), checkfirst=True)

    # 2) Снимаем старый server_default (если был)
    op.alter_column('task', 'priority', server_default=None)

    # 3) Меняем тип. Зависит от того, что реально в БД:
    #    - если там varchar со значениями low/medium/... → UPPER(priority)
    #    - если там integer (0/1/2/3) → CASE WHEN
    op.execute("""
        ALTER TABLE task
        ALTER COLUMN priority TYPE task_priority_enum
        USING UPPER(priority::text)::task_priority_enum
    """)

    # 4) Ставим новый server_default в верхнем регистре
    op.alter_column(
        'task', 'priority',
        server_default=sa.text("'MEDIUM'::task_priority_enum"),
        comment='Приоритет задачи ( LOW, MEDIUM, HIGH, CRITICAL)',
    )


def downgrade() -> None:
    op.alter_column('task', 'priority', server_default=None)

    op.execute("""
        ALTER TABLE task
        ALTER COLUMN priority TYPE VARCHAR(20)
    """)

    op.alter_column(
        'task', 'priority',
        server_default=sa.text("'medium'::character varying"),
    )

    postgresql.ENUM(name='task_priority_enum').drop(op.get_bind(), checkfirst=True)