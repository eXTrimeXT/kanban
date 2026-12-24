# src\app\apps\kanban2\modules\task\task_boards\models\TaskBoardUser.py
from datetime import datetime, timezone
from typing import Optional, Dict, Any

from sqlalchemy import String, Boolean, DateTime, Integer, ForeignKey, event
from sqlalchemy.dialects.postgresql import JSONB   # для PostgreSQL
# from sqlalchemy import JSON                      # универсальный вариант
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.connection import Base
from src.app.apps.kanban2.modules.task.task_boards.schemas.permissions import (
    PermissionSchema,
)


def _default_permissions() -> Dict[str, Any]:
    """Валидная структура прав по умолчанию (всё запрещено)."""
    return PermissionSchema().model_dump()


class TaskBoardUser(Base):
    """Модель пользователей доски задач и их прав."""

    __tablename__ = "task_board_users"
    __table_args__ = {'extend_existing': True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    board_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("task_board.id", ondelete="CASCADE"), nullable=False
    )
    employee_id: Mapped[str] = mapped_column(String(10),ForeignKey("user_profile.employee_id", ondelete="CASCADE"),nullable=False,)
    
    position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)

    # === НОВОЕ ПОЛЕ ===
    permissions: Mapped[Dict[str, Any]] = mapped_column(JSONB,nullable=False,default=_default_permissions,server_default="{}",)

    create_at: Mapped[datetime] = mapped_column( DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False,)
    update_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), onupdate=lambda: datetime.now(timezone.utc))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    remove_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Связи
    board = relationship("TaskBoard", back_populates="board_users")
    user = relationship("UserProfile", back_populates="task_board_memberships")


@event.listens_for(TaskBoardUser, "after_insert")
def _update_project_on_data_create(mapper, connection, target):
    if hasattr(target, 'board') and target.board:
        target.board.touch()


@event.listens_for(TaskBoardUser, "after_update")
def _update_project_on_data_change(mapper, connection, target):
    if hasattr(target, 'board') and target.board:
        target.board.touch()


@event.listens_for(TaskBoardUser, "before_delete")
def _update_project_on_data_delete(mapper, connection, target):
    if hasattr(target, 'board') and target.board:
        target.board.touch()