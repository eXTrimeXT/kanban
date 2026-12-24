from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, Boolean, DateTime, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.connection import Base


class TaskBoard(Base):
    """Модель доски задач проекта (связь 1 к 1 с проектом)."""
    
    __tablename__ = "task_board"
    __table_args__ = {'extend_existing': True} 
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("project.id", ondelete="CASCADE"), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    create_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    update_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), onupdate=lambda: datetime.now(timezone.utc))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    remove_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_activity_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True
    )
    
    # Связи
    project = relationship("Project", back_populates="task_board", passive_deletes=True)
    columns = relationship("TaskColumn", back_populates="board", cascade="all, delete-orphan")
    board_users = relationship("TaskBoardUser", back_populates="board", cascade="all, delete-orphan")
    tasks = relationship( "Task", back_populates="board", cascade="all, delete-orphan", passive_deletes=True,)
    
    
    def touch(self) -> None:
        """Обновить метку активности и update_at."""
        now = datetime.now(timezone.utc)
        self.last_activity_at = now