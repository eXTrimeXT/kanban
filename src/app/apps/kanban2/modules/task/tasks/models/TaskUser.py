from datetime import datetime, timezone
from typing import Optional, Dict, Any

from sqlalchemy import String, Boolean, DateTime, Integer, ForeignKey, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.connection import Base
# Импортируем схему прав, если она нужна для задач, или создадим новую
# from src.app.apps.kanban2.modules.task.task.schemas.permissions import TaskPermissionSchema


class TaskUser(Base):
    """Модель связи пользователя с задачей (назначенные исполнители/наблюдатели)."""

    __tablename__ = "task_users"
    __table_args__ = {'extend_existing': True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    
    # Связь с задачей
    task_id: Mapped[int] = mapped_column(
        Integer, 
        ForeignKey("task.id", ondelete="CASCADE"), 
        nullable=False
    )
    
    # Связь с пользователем
    employee_id: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("user_profile.employee_id", ondelete="CASCADE"),
        nullable=False,
    )
    
    # Роль пользователя в задаче (например: executor, observer, reviewer)
    role: Mapped[str] = mapped_column(String, nullable=False, default="executor")
    
    # Дата назначения
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    remove_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Связи
    task = relationship("Task", back_populates="assigned_users")
    user = relationship("UserProfile", back_populates="task_assignments")


@event.listens_for(TaskUser, "after_insert")
def _update_task_on_user_assign(mapper, connection, target):
    """Обновляем timestamp задачи при назначении пользователя."""
    if hasattr(target, 'task') and target.task:
        target.task.touch()


@event.listens_for(TaskUser, "after_update")
def _update_task_on_user_change(mapper, connection, target):
    """Обновляем timestamp задачи при изменении назначения."""
    if hasattr(target, 'task') and target.task:
        target.task.touch()


@event.listens_for(TaskUser, "before_delete")
def _update_task_on_user_remove(mapper, connection, target):
    """Обновляем timestamp задачи при удалении назначения."""
    if hasattr(target, 'task') and target.task:
        target.task.touch()