from datetime import date, datetime
from typing import Optional

from sqlalchemy import String, Date, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from ..database.zup_connection import ZupBase


class ZupPositions(ZupBase):
    __tablename__ = "zup_positions"

    guid: Mapped[str] = mapped_column(
        String(36), primary_key=True, comment="GUID должности"
    )
    name: Mapped[str] = mapped_column(
        String(1000), nullable=False, comment="Название должности"
    )
    name_en: Mapped[Optional[str]] = mapped_column(
        String(1000), nullable=True, comment="Название должности (EN)"
    )

    creation_date: Mapped[Optional[date]] = mapped_column(
        Date, nullable=True, comment="Дата создания"
    )
    expiration_date: Mapped[Optional[date]] = mapped_column(
        Date, nullable=True, comment="Дата истечения"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, comment="Дата создания записи"
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True, comment="Дата обновления записи"
    )

    def __repr__(self) -> str:
        return f"<ZupPositions(guid={self.guid}, name='{self.name}')>"