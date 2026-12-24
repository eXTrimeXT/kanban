from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.core.database.connection import Base


class TaskColumn(Base):
    """Модель статусов задач для канбан-доски"""
    
    __tablename__ = "task_column"
    
    id = Column(Integer, primary_key=True)
    board_id = Column(Integer, ForeignKey("task_board.id", ondelete="CASCADE"), nullable=False, comment="ID доски (NULL - глобальный статус)")
    name = Column(String(100), nullable=False, unique=False, comment="Название статуса")
    description = Column(String(500), nullable=True, comment="Описание статуса")
    order_index = Column(Integer, nullable=False, default=0, comment="Порядковый номер для сортировки колонок")
    color = Column(String(7), nullable=True, comment="Цвет статуса в HEX формате (#RRGGBB)")
    is_default = Column(Boolean, default=False, comment="Является ли статусом по умолчанию")
    is_final = Column(Boolean, default=False, comment="Является ли завершающим статусом")
    is_active = Column(Boolean, default=True, comment="Активен ли статус")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), comment="Дата создания")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment="Дата обновления")
    
    # Relationships
    board = relationship("TaskBoard", back_populates="columns")
    tasks = relationship( "Task", back_populates="column", passive_deletes=True, )
    
    def __repr__(self):
        return f"<TaskColumns(id={self.id}, name='{self.name}', code='{self.code}')>"
    
    @property
    def project_id(self) -> int:
        return self.board.project_id