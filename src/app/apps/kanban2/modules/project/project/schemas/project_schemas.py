from datetime import datetime, date
from typing import Optional, List, Any, Dict
from pydantic import BaseModel, Field, ConfigDict

from ....user.user_profile.schemas.UserProfile import UserProfileFullResponse

# Импортируем настоящие enum классы, а не переопределяем их
from ..models.Enums import ProjectPriority, ProjectStatus

# --- Модели для финансов ---

class FinanceItem(BaseModel):
    """Элемент расхода"""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    amount: float = Field(..., ge=0, description="Сумма расхода")
    comment: Optional[str] = Field(default=None, description="Комментарий")


class FinancesData(BaseModel):
    """Финансовые данные проекта"""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    expenses: Optional[List[FinanceItem]] = Field(default=None, description="Список расходов")
    replenishments: Optional[List[FinanceItem]] = Field(default=None, description="История пополнений")

class ProjectFinancialSummary(BaseModel):
    """Итоговые финансовые данные проекта"""
    total_expenses: float = Field(default=0, description="Общая сумма расходов")
    total_replenishments: float = Field(default=0, description="Общая сумма пополнений")
    balance: float = Field(default=0, description="Баланс (пополнения - расходы)")

class ProjectFilter(BaseModel):
    """Фильтры для списка проектов."""
    # Поиск
    search: Optional[str] = Field(None, description="Поиск по названию проекта")

    # Статус/приоритет (используем enum типы)
    status: Optional[ProjectStatus] = Field(None, description="Фильтр по статусу")
    priority: Optional[ProjectPriority] = Field(None, description="Фильтр по приоритету")

    # Ответственные
    manager_id: Optional[str] = None
    initiator_id: Optional[str] = None

    # Даты (диапазоны)
    created_from: Optional[datetime] = None
    created_to: Optional[datetime] = None
    start_date_from: Optional[date] = None
    start_date_to: Optional[date] = None
    end_date_from: Optional[date] = None
    end_date_to: Optional[date] = None

    # Активность
    is_active: bool = True

    # Сортировка
    order_by: str = Field("create_at", description="create_at | update_at | last_activity_at | name")
    order_desc: bool = True


# --- Основные схемы проекта ---

class ProjectDataBase(BaseModel):
    """Базовые данные проекта"""
    big_description: Optional[str] = None
    start_date: Optional[date] = Field(default=None, description="Дата начала (YYYY-MM-DD)")
    end_date: Optional[date] = Field(default=None, description="Дата окончания (YYYY-MM-DD)")
    initiator_id: Optional[str] = Field(default=None, max_length=10)
    manager_id: Optional[str] = Field(default=None, max_length=10)
    
    status: ProjectStatus = Field(
        default=ProjectStatus.PLANNING, 
        description="Статус проекта"
    )
    priority: ProjectPriority = Field(
        default=ProjectPriority.MEDIUM, 
        description="Приоритет проекта"
    )
    
    finances: Optional[FinancesData] = None
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "big_description": "Описание проекта",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
                "initiator_id": "12345",
                "manager_id": "12345",
                "status": "planning",
                "priority": "medium",
                "finances": {
                    "expenses": [
                        {
                            "amount": 1000.0,
                            "comment": "Закупка оборудования"
                        }
                    ],
                    "replenishments": [
                        {
                            "amount": 5000.0,
                            "comment": "Начальное финансирование"
                        }
                    ]
                }
            }
        }
    )


class ProjectDataCreate(ProjectDataBase):
    """Данные для создания дополнительной информации о проекте"""
    pass


class ProjectDataUpdate(BaseModel):
    """Данные для обновления дополнительной информации о проекте"""
    # Делаем все поля опциональными для PATCH запроса
    big_description: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    initiator_id: Optional[str] = None
    manager_id: Optional[str] = None
    status: Optional[ProjectStatus] = None
    priority: Optional[ProjectPriority] = None
    finances: Optional[FinancesData] = None
    
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "big_description": "Описание проекта",
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
                "initiator_id": "12345",
                "manager_id": "12345",
                "status": "planning",
                "priority": "medium",
                "finances": {
                    "expenses": [
                        {
                            "amount": 1000.0,
                            "comment": "Закупка оборудования"
                        }
                    ],
                    "replenishments": [
                        {
                            "amount": 5000.0,
                            "comment": "Начальное финансирование"
                        }
                    ]
                }
            }
        }
    )


class ProjectDataResponse(ProjectDataBase):
    """Ответ с дополнительной информацией о проекте"""
    # id: int
    # project_id: int
    create_at: datetime
    update_at: Optional[datetime] = None
    is_active: bool
    
    model_config = ConfigDict(from_attributes=True)


class ProjectBase(BaseModel):
    """Базовая модель проекта"""
    name: str = Field(..., min_length=1, max_length=255, description="Название проекта")


class ProjectCreate(ProjectBase):
    """Данные для создания проекта"""
    data: Optional[ProjectDataCreate] = Field(default=None, description="Дополнительные данные проекта")


class ProjectUpdate(BaseModel):
    """Данные для обновления проекта"""
    name: Optional[str] = Field(default=None, min_length=1, max_length=255, description="Название проекта")
    is_active: Optional[bool] = Field(default=None, description="Статус активности")
    data: Optional[ProjectDataUpdate] = Field(default=None, description="Дополнительные данные проекта")


class ProjectResponse(ProjectBase):
    """Ответ с информацией о проекте"""
    id: int
    create_at: datetime
    update_at: Optional[datetime] = None
    is_active: bool
    remove_at: Optional[datetime] = None
    data: Optional[ProjectDataResponse] = None
    
    model_config = ConfigDict(from_attributes=True)
    financial_summary: Optional[ProjectFinancialSummary] = None


class ProjectStatusCounts(BaseModel):
    planning: int = 0
    in_progress: int = 0
    completed: int = 0
    cancelled: int = 0
    on_hold: int = 0 


class ProjectListResponse(BaseModel):
    """Ответ со списком проектов"""
    items: List[ProjectResponse]
    total: int
    page: int
    page_size: int
    status_counts: ProjectStatusCounts = ProjectStatusCounts()
    global_financial: ProjectFinancialSummary = ProjectFinancialSummary()


# --- Схемы для участников проекта (TaskBoardUser) ---

class TaskBoardUserResponse(BaseModel):
    """Информация об участнике доски задач"""
    id: int
    employee_id: str
    name: str
    role: str
    permissions: Dict[str, Any]
    position: Optional[int] = None
    
    model_config = ConfigDict(from_attributes=True)


class ProjectMemberAdd(BaseModel):
    """Данные для добавления пользователя в проект"""
    employee_id: str = Field(..., description="ID сотрудника из ZUP")
    role: Optional[str] = Field('member', description="ID сотрудника из ZUP")


class ProjectMemberResponse(TaskBoardUserResponse):
    """Информация об участнике проекта (наследует от TaskBoardUserResponse)"""
    user_info: Optional[UserProfileFullResponse] = None


class MemberPermissionsUpdate(BaseModel):
    """Данные для обновления прав участника"""
    permissions: Dict[str, Any] = Field(..., description="Новые права доступа")


# --- Схемы для вложений ---

class AttachmentResponse(BaseModel):
    """Информация о вложении"""
    id: int
    project_id: int
    
    # Кто загрузил
    uploaded_by: Optional[UserProfileFullResponse] = Field(None, description="Профиль пользователя, загрузившего файл")
    
    # Основная информация о файле
    original_name: str = Field(..., description="Исходное имя файла")
    stored_name: str = Field(..., description="Уникальное имя в хранилище")
    file_size: int = Field(..., description="Размер файла в байтах")
    mime_type: str = Field(..., description="MIME-тип файла")
    
    # Дополнительные данные
    description: Optional[str] = Field(None, max_length=500, description="Описание/комментарий к вложению")
    file_metadata: Optional[Dict[str, Any]] = Field(None, description="Дополнительные метаданные файла")
    
    # Временные метки
    created_at: datetime = Field(..., description="Дата и время создания")

    model_config = ConfigDict(from_attributes=True)


class AttachmentListResponse(BaseModel):
    """Список вложений проекта"""
    items: List[AttachmentResponse]
    total: int


# --- Схемы для экспорта и временных меток ---

class TaskBoardExport(BaseModel):
    """Экспортированные данные доски задач"""
    board_data: dict
    exported_at: datetime


class TimestampResponse(BaseModel):
    """Временная метка последнего изменения"""
    timestamp: datetime


# --- Полная информация о проекте ---

class ProjectFullResponse(BaseModel):
    """Полная информация о проекте с участниками и вложениями"""
    project: ProjectResponse
    users: List[ProjectMemberResponse]
    attachments: List[AttachmentResponse]
    
    model_config = ConfigDict(from_attributes=True)
    

class AttachmentUploadForm(BaseModel):
    metadata: Optional[str] = Field(None, description="JSON строка с метаданными")