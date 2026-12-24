"""add base priority

Revision ID: e71de1d697e6
Revises: 64cf0fabc13f
Create Date: 2026-10-20 10:18:31.700857

"""
from typing import Sequence, Union
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e71de1d697e6'
down_revision: Union[str, Sequence[str], None] = '64cf0fabc13f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    
    # Создаем таблицу task_priority, если она еще не существует

    
    # Добавляем базовые приоритеты
    now = datetime.now(timezone.utc)
    
    priorities = [
        {
            'name': 'Критический',
            'description': 'Требует немедленного решения, блокирует работу',
            'is_default': False,
            'is_active': True,
            'create_at': now
        },
        {
            'name': 'Высокий',
            'description': 'Важная задача, должна быть выполнена в ближайшее время',
            'is_default': False,
            'is_active': True,
            'create_at': now
        },
        {
            'name': 'Средний',
            'description': 'Стандартный приоритет для обычных задач',
            'is_default': True,
            'is_active': True,
            'create_at': now
        },
        {
            'name': 'Низкий',
            'description': 'Задача может быть выполнена при наличии свободного времени',
            'is_default': False,
            'is_active': True,
            'create_at': now
        },
    ]
    
    # Вставляем данные
    op.bulk_insert(
        sa.table(
            'task_priority',
            sa.column('name', sa.String),
            sa.column('description', sa.String),
            sa.column('is_default', sa.Boolean),
            sa.column('is_active', sa.Boolean),
            sa.column('create_at', sa.DateTime),
        ),
        priorities
    )


def downgrade() -> None:
    """Downgrade schema."""
    
    # Удаляем таблицу task_priority
    op.drop_table('task_priority')