from datetime import datetime, timezone
from typing import Optional
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.app.apps.zup.users.models import ZupEmployee
from src.app.apps.zup.users.schemas import ZupEmployeeCreate

logger = logging.getLogger(__name__)


class EmployeeService:
    """Сервис для синхронизации сотрудников из внешней системы ZUP."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def sync_employee(
            self,
            employee_data: ZupEmployeeCreate
    ) -> ZupEmployee:
        """
        Синхронизировать одного сотрудника (upsert).
        
        Если сотрудник существует - обновляем, если нет - создаем.
        """
        # Проверяем существование по employee_id
        stmt = select(ZupEmployee).where(
            ZupEmployee.employee_id == employee_data.employee_id
        )
        result = await self.db.execute(stmt)
        existing_employee = result.scalar_one_or_none()

        if existing_employee:
            # Обновляем существующего сотрудника
            for key, value in employee_data.model_dump().items():
                if hasattr(existing_employee, key):
                    setattr(existing_employee, key, value)

            existing_employee.updated_at = datetime.now(timezone.utc)

            # Если есть дата увольнения, помечаем как неактивного
            if employee_data.dismissal_date:
                existing_employee.is_active = False

            await self.db.flush()
            logger.info(f"Обновлен сотрудник: {employee_data.employee_id}")
            return existing_employee
        else:
            # Создаем нового сотрудника
            new_employee = ZupEmployee(
                **employee_data.model_dump(),
                created_at=datetime.now(timezone.utc),
                is_active=True if not employee_data.dismissal_date else False
            )
            self.db.add(new_employee)
            await self.db.flush()
            logger.info(f"Создан новый сотрудник: {employee_data.employee_id}")
            return new_employee

    async def sync_employees_batch(
            self,
            employees_data: list[ZupEmployeeCreate]
    ) -> dict:
        """
        Синхронизировать пакет сотрудников.
        
        Returns:
            dict со статистикой: {created: int, updated: int, errors: int}
        """
        stats = {"created": 0, "updated": 0, "errors": 0}

        for employee_data in employees_data:
            try:
                await self.sync_employee(employee_data)

                # Определяем, был ли это create или update
                stmt = select(ZupEmployee).where(
                    ZupEmployee.employee_id == employee_data.employee_id,
                    ZupEmployee.created_at == ZupEmployee.updated_at
                )
                result = await self.db.execute(stmt)
                is_new = result.scalar_one_or_none() is not None

                if is_new:
                    stats["created"] += 1
                else:
                    stats["updated"] += 1

            except Exception as e:
                logger.error(f"Ошибка синхронизации сотрудника {employee_data.employee_id}: {e}")
                stats["errors"] += 1
                continue

        await self.db.commit()
        logger.info(f"Синхронизация завершена: {stats}")
        return stats

    async def get_employee_by_id(
            self,
            employee_id: str
    ) -> Optional[ZupEmployee]:
        """Получить сотрудника по employee_id."""
        stmt = select(ZupEmployee).where(
            ZupEmployee.employee_id == employee_id
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_employees_by_ids(
            self,
            employee_ids: list[str]
    ) -> list[ZupEmployee]:
        """Получить список сотрудников по ID."""
        if not employee_ids:
            return []

        stmt = select(ZupEmployee).where(
            ZupEmployee.employee_id.in_(employee_ids)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def search_employees(
            self,
            search_term: str,
            limit: int = 50
    ) -> list[ZupEmployee]:
        """Поиск сотрудников по ФИО или employee_id."""
        search_pattern = f"%{search_term}%"

        stmt = select(ZupEmployee).where(
            (ZupEmployee.employee_id.ilike(search_pattern)) |
            (ZupEmployee.last_name.ilike(search_pattern)) |
            (ZupEmployee.first_name.ilike(search_pattern)) |
            (ZupEmployee.middle_name.ilike(search_pattern))
        ).limit(limit)

        result = await self.db.execute(stmt)
        return result.scalars().all()