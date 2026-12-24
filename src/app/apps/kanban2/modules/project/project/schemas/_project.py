from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime, date

# --- Модели для финансов ---

class ExpenseItem(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    category: str = Field(..., description="Категория расхода")
    amount: float = Field(..., ge=0, description="Сумма расхода")
    comment: Optional[str] = Field(default=None, description="Комментарий")

class ReplenishmentItem(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    date: Optional[str] = Field(default=None, description="Дата пополнения (YYYY-MM-DD)")
    amount: float = Field(..., ge=0, description="Сумма пополнения")
    source: Optional[str] = Field(default=None, description="Источник")

class FinancesData(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    expenses: Optional[List[ExpenseItem]] = Field(default=None, description="Список расходов")
    replenishments: Optional[List[ReplenishmentItem]] = Field(default=None, description="История пополнений")

# --- Основные схемы проекта ---

class ProjectDataBase(BaseModel):
    big_description: Optional[str] = None
    # для входа/выхода API оставляем str/date
    start_date: Optional[date] = Field(default=None, description="Дата начала (YYYY-MM-DD)")
    end_date: Optional[date] = Field(default=None, description="Дата окончания (YYYY-MM-DD)")
    initiator_id: Optional[str] = Field(default=None, max_length=10)
    manager_id: Optional[str] = Field(default=None, max_length=10)
    finances: Optional[FinancesData] = None

class ProjectDataCreate(ProjectDataBase):
    pass

class ProjectDataUpdate(ProjectDataBase):
    pass

class ProjectDataResponse(ProjectDataBase):
    id: int
    project_id: int
    create_at: datetime
    update_at: Optional[datetime] = None
    is_active: bool
    
    model_config = ConfigDict(from_attributes=True)

class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Название проекта")

class ProjectCreate(ProjectBase):
    data: Optional[ProjectDataCreate] = Field(default=None, description="Дополнительные данные проекта")

class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255, description="Название проекта")
    is_active: Optional[bool] = Field(default=None, description="Статус активности")
    data: Optional[ProjectDataUpdate] = Field(default=None, description="Дополнительные данные проекта")

class ProjectResponse(ProjectBase):
    id: int
    create_at: datetime
    update_at: Optional[datetime] = None
    is_active: bool
    remove_at: Optional[datetime] = None
    data: Optional[ProjectDataResponse] = None
    
    model_config = ConfigDict(from_attributes=True)

class ProjectListResponse(BaseModel):
    items: List[ProjectResponse]
    total: int
    page: int
    page_size: int

from ...attachment.schemas.project_attachment import ProjectAttachmentResponse
from ....task.task_boards.schemas.task_board_user import TaskBoardUserWithZupInfo

class ProjectFullResponce(BaseModel):
    project: ProjectResponse
    users: List[TaskBoardUserWithZupInfo]
    attachments: List[ProjectAttachmentResponse]