from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Any, Dict, List
from datetime import datetime


class ProjectAttachmentBase(BaseModel):
    original_name: str = Field(..., description="Имя файла при загрузке")
    file_metadata: Optional[dict] = Field(default_factory=dict, description="Дополнительные метаданные")


class ProjectAttachmentCreate(ProjectAttachmentBase):
    pass


class ProjectAttachmentUpdate(BaseModel):
    original_name: Optional[str] = None
    file_metadata: Optional[dict] = None


class AttachmentResponse(BaseModel):
    """Информация о вложении"""
    id: int
    project_id: int
    original_name: str = Field(..., description="Оригинальное имя файла")
    stored_name: str = Field(..., description="Имя сохраненного файла")
    file_size: int = Field(..., description="Размер файла в байтах")
    mime_type: str = Field(..., description="MIME тип файла")
    file_metadata: Dict[str, Any] = Field(default_factory=dict, description="Метаданные файла")
    created_at: datetime = Field(..., description="Дата создания")
    
    model_config = ConfigDict(from_attributes=True)


class ProjectAttachmentResponse(ProjectAttachmentBase):
    id: int
    project_id: int
    stored_name: str
    file_size: int
    mime_type: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class AttachmentListResponse(BaseModel):
    """Список вложений проекта"""
    items: List[AttachmentResponse]
    total: int

class AttachmentUploadForm(BaseModel):
    metadata: Optional[str] = Field(None, description="JSON строка с метаданными")