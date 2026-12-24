from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel, Field


class ZupEmployeeBase(BaseModel):
    """Базовая схема сотрудника ZUP."""

    guid: str
    guid_person: Optional[str] = None
    employee_id: str = Field(..., min_length=1, max_length=10)

    last_name: Optional[str] = None
    first_name: Optional[str] = None
    middle_name: Optional[str] = None

    last_name_en: Optional[str] = None
    first_name_en: Optional[str] = None
    middle_name_en: Optional[str] = None

    birth_date: Optional[date] = None
    employment_date: Optional[date] = None
    dismissal_date: Optional[date] = None

    phone: Optional[str] = None
    email: Optional[str] = None

    position_guid: Optional[str] = None
    department_guid: Optional[str] = None
    position_name: Optional[str] = None
    department_name: Optional[str] = None


class ZupEmployeeCreate(ZupEmployeeBase):
    """Схема для создания сотрудника ZUP."""
    pass


class ZupEmployeeUpdate(BaseModel):
    """Схема для обновления сотрудника ZUP."""

    last_name: Optional[str] = None
    first_name: Optional[str] = None
    middle_name: Optional[str] = None

    last_name_en: Optional[str] = None
    first_name_en: Optional[str] = None
    middle_name_en: Optional[str] = None

    birth_date: Optional[date] = None
    employment_date: Optional[date] = None
    dismissal_date: Optional[date] = None

    phone: Optional[str] = None
    email: Optional[str] = None

    position_guid: Optional[str] = None
    department_guid: Optional[str] = None
    position_name: Optional[str] = None
    department_name: Optional[str] = None

    is_active: Optional[bool] = None


class EmployeeResponse(ZupEmployeeBase):
    """Схема ответа для сотрудника ZUP."""

    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    is_active: bool

    full_name_ru: str
    full_name_en: str

    class Config:
        from_attributes = True


class ZupEmployeeListResponse(BaseModel):
    """Схема списка сотрудников ZUP."""

    items: list[EmployeeResponse]
    total: int
    page: int
    page_size: int