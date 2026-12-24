from datetime import datetime, timezone
from typing import Optional, Dict, Any
from sqlalchemy import String, Boolean, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from src.core.database.connection import Base
from ..schemas.global_permissions import (
    PermissionSchema as GlobalPermissionSchema,
)


def _default_global_permissions() -> Dict[str, Any]:
    """Валидная структура глобальных прав по умолчанию (всё запрещено)."""
    return GlobalPermissionSchema().model_dump()


class UserProfile(Base):
    """Модель роли пользователя с глобальными правами доступа."""
    __tablename__ = "user_profile"
    __table_args__ = {'extend_existing': True}

    employee_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    role: Mapped[str] = mapped_column(String, nullable=False)

    # Добавляем поля для ФИО, если их нет
    last_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    middle_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    global_permissions: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        default=_default_global_permissions,
        server_default="{}",
    )

    create_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    update_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        onupdate=lambda: datetime.now(timezone.utc)
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    remove_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Связи
    task_board_memberships = relationship(
        "TaskBoardUser",
        back_populates="user",
    )
    initiated_projects = relationship(
        "ProjectData",
        foreign_keys="ProjectData.initiator_id",
        back_populates="initiator",
    )
    managed_projects = relationship(
        "ProjectData",
        foreign_keys="ProjectData.manager_id",
        back_populates="manager",
    )
    task_assignments = relationship(
        "TaskUser",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # ============ Валидация и удобный доступ ============

    @validates("global_permissions")
    def _validate_global_permissions(self, key, value):
        """Гарантирует, что в поле всегда лежит валидная структура схемы."""
        if value is None:
            value = {}
        return GlobalPermissionSchema.model_validate(value).model_dump()

    @property
    def global_permissions_obj(self) -> GlobalPermissionSchema:
        """Удобное чтение прав как Pydantic-объекта."""
        return GlobalPermissionSchema.model_validate(self.global_permissions or {})

    @property
    def full_name_ru(self) -> str:
        """Полное ФИО на русском"""
        parts = [self.last_name, self.first_name, self.middle_name]
        return " ".join(filter(None, parts)).strip() or "Не указано"

    @global_permissions_obj.setter
    def global_permissions_obj(self, value: GlobalPermissionSchema | Dict[str, Any]) -> None:
        """Удобная запись прав объектом схемы или dict."""
        if isinstance(value, GlobalPermissionSchema):
            self.global_permissions = value.model_dump()
        else:
            self.global_permissions = GlobalPermissionSchema.model_validate(value).model_dump()