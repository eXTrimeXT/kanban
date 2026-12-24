from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class PositionBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    guid: str
    name: str
    name_en: Optional[str] = None
    creation_date: Optional[date] = None
    expiration_date: Optional[date] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class PositionRead(PositionBase):
    """Плоское представление должности."""


class PositionListResponse(BaseModel):
    items: List[PositionRead]
    total: int