# src/app/apps/kanban2/modules/task/task/models/Task.py
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    String, Text, Boolean, DateTime, Integer, ForeignKey, Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.connection import Base
from .Enums import TaskPriority
from sqlalchemy import Enum as SQLEnum

class Task(Base):
    """Задача канбан-доски."""

    __tablename__ = "task"
    __table_args__ = (
        # Частые выборки: задачи колонки в порядке, задачи доски
        # Index("ix_task_column_order", "column_id", "order_index"),
        Index("ix_task_board_active", "board_id", "is_active"),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # ---------- Ссылки ----------
    board_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("task_board.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    column_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("task_column.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    # ---------- Данные ----------
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    priority: Mapped[TaskPriority] = mapped_column(
        SQLEnum(TaskPriority, name="task_priority_enum"),
        default=TaskPriority.MEDIUM,
        nullable=False,
        server_default="medium",
        comment="Приоритет задачи ( low, medium, high, critical)",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # ---------- Аудит ----------
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True,
    )
    remove_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    
        # ---------- Сроки ----------
    start_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Дата/время начала задачи",
    )
    due_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Дата/время завершения (дедлайн) задачи",
    )

    # ---------- Связи ----------
    board = relationship(
        "TaskBoard",
        back_populates="tasks",
        passive_deletes=True,
    )
    column = relationship(
        "TaskColumn",
        back_populates="tasks",
        passive_deletes=True,
    )
    assigned_users = relationship(
        "TaskUser",
        back_populates="task",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def touch(self) -> None:
        self.updated_at = datetime.now(timezone.utc)