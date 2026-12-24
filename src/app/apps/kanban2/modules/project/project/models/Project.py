from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy import String, Boolean, DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.connection import Base


class Project(Base):
    __tablename__ = "project"
    __table_args__ = {'extend_existing': True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    create_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=lambda: datetime.now(timezone.utc), 
        nullable=False
    )
    update_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), 
        onupdate=lambda: datetime.now(timezone.utc)
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    remove_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), 
        nullable=True
    )

    last_activity_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True
    )

    # Отношение 1 к 1 с ProjectCard
    card = relationship(
        "ProjectCard",
        back_populates="project",
        uselist=False,  # <-- Добавлено для отношения 1 к 1
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    
    # Отношение 1 к 1 с ProjectData
    data = relationship(
        "ProjectData",
        back_populates="project",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    
    # Отношение 1 к 1 с TaskBoard
    task_board = relationship(
        "TaskBoard",
        back_populates="project",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    
    # Отношение 1 ко многим с ProjectAttachment
    attachments = relationship(
        "ProjectAttachment",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    
    def touch(self) -> None:
        """
        Обновляет поля update_at и last_activity_at текущим временем UTC.
        Используется для явного обновления timestamp при изменениях,
        которые не триггерят автоматическое обновление через onupdate.
        """
        now = datetime.now(timezone.utc)
        self.update_at = now
        self.last_activity_at = now