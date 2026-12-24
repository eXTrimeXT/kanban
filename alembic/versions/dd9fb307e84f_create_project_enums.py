"""create project enums

Revision ID: dd9fb307e84f
Revises: 7de44266f67f
Create Date: 2026-12-09 ...

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'dd9fb307e84f'
down_revision: Union[str, None] = '7de44266f67f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Сначала создаем ENUM типы
    project_status_enum = postgresql.ENUM(
        'PLANNING', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED', 'ON_HOLD',
        name='project_status_enum'
    )
    project_status_enum.create(op.get_bind())
    
    project_priority_enum = postgresql.ENUM(
        'LOW', 'MEDIUM', 'HIGH', 'CRITICAL',
        name='project_priority_enum'
    )
    project_priority_enum.create(op.get_bind())
    
    # Шаг 1: Удаляем старые server_default
    op.alter_column('project_data', 'status', server_default=None)
    op.alter_column('project_data', 'priority', server_default=None)
    
    # Шаг 2: Изменяем тип колонок с преобразованием регистра через UPPER()
    op.execute("""
        ALTER TABLE project_data 
        ALTER COLUMN status TYPE project_status_enum 
        USING UPPER(status)::project_status_enum
    """)
    
    op.execute("""
        ALTER TABLE project_data 
        ALTER COLUMN priority TYPE project_priority_enum 
        USING UPPER(priority)::project_priority_enum
    """)
    
    # Шаг 3: Устанавливаем новые server_default для enum типов
    op.alter_column('project_data', 'status',
               server_default=sa.text("'PLANNING'::project_status_enum"))
    
    op.alter_column('project_data', 'priority',
               server_default=sa.text("'MEDIUM'::project_priority_enum"))


def downgrade() -> None:
    # Шаг 1: Убираем server_default
    op.alter_column('project_data', 'priority', server_default=None)
    op.alter_column('project_data', 'status', server_default=None)
    
    # Шаг 2: Возвращаем колонки к VARCHAR (значения останутся в верхнем регистре)
    op.execute("""
        ALTER TABLE project_data 
        ALTER COLUMN status TYPE VARCHAR(50)
    """)
    
    op.execute("""
        ALTER TABLE project_data 
        ALTER COLUMN priority TYPE VARCHAR(20)
    """)
    
    # Шаг 3: Восстанавливаем старые server_default в нижнем регистре
    op.alter_column('project_data', 'status',
               server_default=sa.text("'planning'::character varying"))
    
    op.alter_column('project_data', 'priority',
               server_default=sa.text("'medium'::character varying"))
    
    # Шаг 4: Удаляем ENUM типы
    project_priority_enum = postgresql.ENUM(name='project_priority_enum')
    project_priority_enum.drop(op.get_bind())
    
    project_status_enum = postgresql.ENUM(name='project_status_enum')
    project_status_enum.drop(op.get_bind())