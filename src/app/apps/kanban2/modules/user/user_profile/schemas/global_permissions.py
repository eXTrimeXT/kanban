# src\app\apps\kanban2\modules\user\user_profile\schemas\global_permissions.py
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


# Уровень доступа к операциям со списком/информацией о проектах
ProjectAccessLevel = Literal["all", "member", "none"]


class PermissionSchema(BaseModel):
    """Схема для валидации глобальных прав доступа."""

    model_config = ConfigDict(extra="forbid")

    view_project_list: ProjectAccessLevel = Field(
        "member",
        description="Просмотр проектов в списке (все / в которых состою / никакие)",
    )
    view_project_info: ProjectAccessLevel = Field(
        "member",
        description="Открытие информации о проекте (все / в которых состою / никакие)",
    )
    create_projects: bool = Field(
        False,
        description="Создание новых проектов (да / нет)",
    )