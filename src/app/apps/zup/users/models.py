from datetime import datetime, date
from typing import Optional
from sqlalchemy import String, DateTime, Date
from sqlalchemy.orm import Mapped, mapped_column

from src.app.apps.zup.database.zup_connection import ZupBase


class ZupEmployee(ZupBase):
    """Модель сотрудника из системы ZUP."""

    __tablename__ = "zup_employees"

    # Primary key
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    # Идентификаторы
    guid: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    guid_person: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    employee_id: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)

    # ФИО на русском
    last_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    middle_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # ФИО на английском
    last_name_en: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    first_name_en: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    middle_name_en: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Даты
    birth_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    employment_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    dismissal_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # Контакты
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Позиция и отдел
    position_guid: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    department_guid: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    position_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    department_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Метаданные
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    @property
    def full_name_ru(self) -> str:
        """Полное ФИО на русском."""
        parts = [self.last_name, self.first_name, self.middle_name]
        return " ".join(filter(None, parts)).strip() or "Не указано"

    @property
    def full_name_en(self) -> str:
        """Полное ФИО на английском."""
        parts = [self.last_name_en, self.first_name_en, self.middle_name_en]
        return " ".join(filter(None, parts)).strip() or "Not specified"

    def __repr__(self):
        return f"<ZupEmployee(id={self.id}, employee_id='{self.employee_id}', name='{self.full_name_ru}')>"