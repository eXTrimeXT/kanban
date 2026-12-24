from datetime import datetime, timezone, date
from typing import Optional
from sqlalchemy import Date

from sqlalchemy import String, Boolean, DateTime, Integer, ForeignKey, event,  Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.database.connection import Base
from .Enums import ProjectStatus, ProjectPriority 


class ProjectData(Base):
    """Модель дополнительных данных проекта."""
    
    __tablename__ = "project_data"
    __table_args__ = {'extend_existing': True}
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("project.id", ondelete="CASCADE"), unique=True, nullable=False)
    big_description: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    # Статус и приоритет проекта
    status: Mapped[ProjectStatus] = mapped_column(
        SQLEnum(ProjectStatus, name="project_status_enum"),
        default=ProjectStatus.PLANNING,
        nullable=False,
        server_default = "planning",
        comment="Статус проекта ( planning, in_progress, completed, cancelled, on_hold)",
    )
    priority: Mapped[ProjectPriority] = mapped_column(
        SQLEnum(ProjectPriority, name="project_priority_enum"),
        default=ProjectPriority.MEDIUM,
        nullable=False,
        server_default = "medium",
        comment="Приоритет проекта ( low, medium, high, critical)",
    )
    
    # Сроки проекта
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, comment="Дата начала проекта")
    end_date:   Mapped[Optional[date]] = mapped_column(Date, nullable=True, comment="Дата окончания проекта")

    # Ответственные лица (FK на UserProfile)
    initiator_id: Mapped[Optional[str]] = mapped_column(
        String(10), 
        ForeignKey("user_profile.employee_id", ondelete="SET NULL"), 
        nullable=True, 
        comment="Инициатор проекта"
    )
    manager_id: Mapped[Optional[str]] = mapped_column(
        String(10), 
        ForeignKey("user_profile.employee_id", ondelete="SET NULL"), 
        nullable=True, 
        comment="Менеджер проекта"
    )
    
    # Гибкая структура для финансовых операций (расходы и пополнения)
    finances: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True, comment="Финансовые данные проекта (расходы и пополнения)")
    
    create_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    update_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), onupdate=lambda: datetime.now(timezone.utc))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    
    # Связи
    project = relationship("Project", back_populates="data")
    initiator = relationship("UserProfile", foreign_keys=[initiator_id], back_populates="initiated_projects")
    manager = relationship("UserProfile", foreign_keys=[manager_id], back_populates="managed_projects")


    def touch(self) -> None:
        """
        Обновляет поле update_at текущим временем UTC.
        """
        self.update_at = datetime.now(timezone.utc)
    
    
@event.listens_for(ProjectData, "after_insert")
def _update_project_on_data_create(mapper, connection, target):
    if hasattr(target, 'project') and target.project:
        target.project.touch()

@event.listens_for(ProjectData, "after_update")
def _update_project_on_data_change(mapper, connection, target):
    if hasattr(target, 'project') and target.project:
        target.project.touch()

@event.listens_for(ProjectData, "before_delete")
def _update_project_on_data_delete(mapper, connection, target):
    if hasattr(target, 'project') and target.project:
        target.project.touch()