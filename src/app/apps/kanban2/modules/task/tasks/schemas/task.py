from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..models.Enums import TaskPriority


class TaskBase(BaseModel):
    title: str = Field(..., max_length=255)
    description: Optional[str] = None
    order_index: int = 0
    priority: TaskPriority = TaskPriority.MEDIUM
    is_active: bool = True
    start_at: Optional[datetime] = None
    due_at: Optional[datetime] = None


class TaskCreate(TaskBase):
    column_id: Optional[int] = None

    @model_validator(mode="after")
    def _check_dates(self):
        if self.start_at and self.due_at and self.due_at < self.start_at:
            raise ValueError("due_at не может быть раньше start_at")
        return self


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    order_index: Optional[int] = None
    priority: Optional[TaskPriority] = None
    is_active: Optional[bool] = None
    column_id: Optional[int] = None
    start_at: Optional[datetime] = None
    due_at: Optional[datetime] = None

    @model_validator(mode="after")
    def _check_dates(self):
        # Проверяем только если оба поля пришли в запросе.
        if self.start_at and self.due_at and self.due_at < self.start_at:
            raise ValueError("due_at не может быть раньше start_at")
        return self


class TaskReorderItem(BaseModel):
    id: int
    order_index: int


class TaskReorderRequest(BaseModel):
    items: list[TaskReorderItem] = Field(..., min_length=1)


class TaskMoveRequest(BaseModel):
    column_id: Optional[int] = None
    order_index: int = 0


class TaskResponse(TaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    column_id: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    remove_at: Optional[datetime] = None


class TaskListFilter(BaseModel):
    """Фильтры для list_by_project."""
    only_active: bool = True
    employee_id: Optional[int] = None
    is_final: Optional[bool] = None