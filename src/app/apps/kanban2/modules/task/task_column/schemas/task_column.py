from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------- Base ----------
class TaskColumnBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Название статуса")
    description: Optional[str] = Field(None, max_length=500)
    order_index: int = Field(0, ge=0, description="Порядковый номер для сортировки")
    color: Optional[str] = Field(None, description="HEX-цвет (#RRGGBB)")
    is_default: bool = False
    is_final: bool = False
    is_active: bool = True

    @field_validator("color")
    @classmethod
    def validate_color(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if len(v) != 7 or not v.startswith("#"):
            raise ValueError("Цвет должен быть в формате #RRGGBB")
        try:
            int(v[1:], 16)
        except ValueError:
            raise ValueError("Цвет должен быть в формате #RRGGBB")
        return v.upper()



# ---------- Create ----------
class TaskColumnCreate(TaskColumnBase):
    # project_id приходит из path/query роутера, не из тела
    pass


# ---------- Update ----------
class TaskColumnUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    order_index: Optional[int] = Field(None, ge=0)
    color: Optional[str] = None
    is_default: Optional[bool] = None
    is_final: Optional[bool] = None
    is_active: Optional[bool] = None
    # board_id/project_id здесь НЕ меняем — привязка задаётся при создании

    _validate_color = field_validator("color")(TaskColumnBase.validate_color.__func__)

# ---------- Read ----------
class TaskColumnResponse(TaskColumnBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime


# ---------- Reorder ----------
class TaskColumnReorderItem(BaseModel):
    id: int
    order_index: int = Field(..., ge=0)


class TaskColumnReorderRequest(BaseModel):
    items: list[TaskColumnReorderItem] = Field(..., min_length=1)