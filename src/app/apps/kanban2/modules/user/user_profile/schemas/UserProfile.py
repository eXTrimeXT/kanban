from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field

from .global_permissions import PermissionSchema

from src.app.apps.zup.users.schemas import EmployeeResponse, EmployeesByIdsResponse


# ---------- базовые ----------
class UserProfileBase(BaseModel):
    employee_id: str = Field(..., min_length=1, max_length=10)
    role: str = Field(..., min_length=1)
    global_permissions: Optional[PermissionSchema] = None
    is_active: bool = True

    model_config = ConfigDict(from_attributes=True)


class UserProfileCreate(UserProfileBase):
    pass


class UserProfileUpdate(BaseModel):
    role: Optional[str] = Field(None, min_length=1)
    global_permissions: Optional[PermissionSchema] = None
    is_active: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)


# ---------- ответы CRUD ----------
class UserProfileResponse(UserProfileBase):
    """
    Профиль + ФИО/департамент/должность.
    Поля PersonInfoMixin заполняются сервисом из ЗУП, не из ORM.
    """

    create_at: datetime
    update_at: Optional[datetime] = None
    remove_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
    
class ZupFullResponse(EmployeeResponse):
    """"""

class UserProfileFullResponse(UserProfileResponse, ZupFullResponse):
    """"""

class UserProfileListResponse(BaseModel):
    items: list[UserProfileFullResponse]
    total: int






