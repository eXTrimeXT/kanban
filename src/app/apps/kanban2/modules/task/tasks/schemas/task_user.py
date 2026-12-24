from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class TaskUserCreate(BaseModel):
    """Схема для создания связи пользователя с задачей."""
    task_id: int = Field(..., description="ID задачи")
    employee_id: str = Field(..., min_length=1, max_length=10, description="ID сотрудника")
    role: str = Field(default="executor", description="Роль пользователя в задаче")


class TaskUserUpdate(BaseModel):
    """Схема для обновления связи пользователя с задачей."""
    role: Optional[str] = Field(None, description="Роль пользователя в задаче")
    is_active: Optional[bool] = Field(None, description="Статус активности")


class TaskUserResponse(BaseModel):
    """Схема ответа для связи пользователя с задачей."""
    id: int
    task_id: int
    employee_id: str
    full_name_ru: Optional[str] = None
    role: str
    assigned_at: datetime
    is_active: bool
    remove_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TaskUserListResponse(BaseModel):
    """Схема списка связей пользователей с задачей."""
    items: list[TaskUserResponse]
    total: int