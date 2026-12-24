from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class TaskBoardUserBase(BaseModel):
    """Базовая схема."""
    employee_id: str = Field(..., max_length=10)
    position: Optional[int] = None
    name: Optional[str] = "Aboba"
    role: Optional[str] = "user"
    is_active: bool = True


class TaskBoardUserCreate(TaskBoardUserBase):
    """Схема для создания записи — на входе project_id, а не board_id."""
    project_id: int


class TaskBoardUserUpdate(BaseModel):
    """Схема для обновления записи (все поля опциональны)."""
    position: Optional[int] = None
    name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    remove_at: Optional[datetime] = None


class TaskBoardUserResponse(BaseModel):
    """Схема ответа — на выходе project_id, а не board_id."""
    id: int
    project_id: int
    employee_id: str
    position: Optional[int] = None
    name: Optional[str] = None
    role: Optional[str] = None
    is_active: bool = True
    create_at: datetime
    update_at: Optional[datetime] = None
    remove_at: Optional[datetime] = None
    
    # Новые поля для ФИО
    last_name: Optional[str] = None
    first_name: Optional[str] = None
    middle_name: Optional[str] = None
    initials: Optional[str] = None
    fio: Optional[str] = None

    model_config = ConfigDict(
        from_attributes=True
    )


class TaskBoardUserWithZupInfo(TaskBoardUserResponse):
    """Расширенная схема с данными из ZUP."""
    pass