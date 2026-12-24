from typing import List, Optional

from datetime import date
from fastapi import HTTPException
from sqlalchemy import select , func
from sqlalchemy.ext.asyncio import AsyncSession 

from .models import ZupPositions
from .schemas import PositionRead


class PositionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ---------- чтение ----------

    async def get_all_positions(self) -> List[ZupPositions]:
        """Получить плоский список всех должностей."""
        stmt = select(ZupPositions).order_by(ZupPositions.name)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_position_by_guid(self, guid: str) -> Optional[ZupPositions]:
        """Получить конкретную должность по GUID."""
        stmt = select(ZupPositions).where(ZupPositions.guid == guid)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_position_by_guid_or_404(self, guid: str) -> ZupPositions:
        """Получить должность по GUID или 404."""
        position = await self.get_position_by_guid(guid)
        if not position:
            raise HTTPException(404, f"Должность {guid} не найдена")
        return position

    async def get_active_positions(self) -> List[ZupPositions]:
        """
        Получить только активные должности.
        Активная = expiration_date IS NULL или expiration_date >= сегодня.
        """
        stmt = (
            select(ZupPositions)
            .where(
                (ZupPositions.expiration_date.is_(None))
                | (ZupPositions.expiration_date >= date.today())
            )
            .order_by(ZupPositions.name)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def search_by_name(self, search_term: str) -> List[ZupPositions]:
        """
        Поиск должностей по названию (регистронезависимый, частичное совпадение).
        Ищет как в name, так и в name_en.
        """
        pattern = f"%{search_term}%"
        stmt = (
            select(ZupPositions)
            .where(
                (ZupPositions.name.ilike(pattern))
                | (ZupPositions.name_en.ilike(pattern))
            )
            .order_by(ZupPositions.name)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    # ---------- пагинация + total (как в UserProfileService) ----------

    async def get_paginated(
        self,
        skip: int = 0,
        limit: int = 100,
        only_active: Optional[bool] = None,
    ) -> tuple[List[PositionRead], int]:
        """
        Постраничный список должностей + общее количество.
        Возвращает (list[PositionRead], total) — готово для PositionListResponse.
        """
        base = select(ZupPositions)
        if only_active is True:
            base = base.where(
                (ZupPositions.expiration_date.is_(None))
                | (ZupPositions.expiration_date >= date.today())
            )
        elif only_active is False:
            base = base.where(
                ZupPositions.expiration_date.is_not(None)
                & (ZupPositions.expiration_date < date.today())
            )

        total = await self.db.scalar(
            select(func.count()).select_from(base.subquery())
        )
        rows = (
            await self.db.execute(
                base.order_by(ZupPositions.name).offset(skip).limit(limit)
            )
        ).scalars().all()

        return (
            [PositionRead.model_validate(r) for r in rows],
            total or 0,
        )