import logging
from typing import List, Optional

from sqlalchemy import and_, func, select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.utils.normalise_employee_id import normalise_employee_id

from .models import Employee
from ..positions.models import ZupPositions
from ..departments.models import ZupDepartment
from .schemas import EmployeeResponse

logger = logging.getLogger(__name__)


def _employee_query():
    """
    Базовый SELECT: Employee + position_name + department_name через outerjoin.
    Возвращает кортеж (Employee, position_name, department_name).
    """
    return (
        select(
            Employee,
            ZupPositions.name.label("position_name"),
            ZupDepartment.name.label("department_name"),
        )
        .outerjoin(ZupPositions, Employee.position_guid == ZupPositions.guid)
        .outerjoin(ZupDepartment, Employee.department_guid == ZupDepartment.guid)
    )


def _row_to_response(row) -> EmployeeResponse:
    """Собрать EmployeeResponse из строки (Employee, position_name, department_name)."""
    employee, position_name, department_name = row
    return EmployeeResponse(
        **EmployeeResponse.model_validate(employee).model_dump(
            exclude={"position_name", "department_name"}
        ),
        position_name=position_name,
        department_name=department_name,
    )


def _rows_to_responses(rows) -> list[EmployeeResponse]:
    return [_row_to_response(r) for r in rows]


class EmployeeService:
    """Сервис для работы с сотрудниками (только чтение)"""

    # ---------- списки ----------

    @staticmethod
    async def get_all_employees(
        session: AsyncSession,
        limit: int = 100,
        offset: int = 0,
    ) -> list[EmployeeResponse]:
        try:
            query = (
                _employee_query()
                .order_by(Employee.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            result = await session.execute(query)
            return _rows_to_responses(result.all())
        except Exception as e:
            logger.error(f"Ошибка получения списка сотрудников: {e}")
            raise

    # ---------- одиночные ----------

    @staticmethod
    async def get_employee_by_guid(
        session: AsyncSession,
        guid: str,
    ) -> Optional[EmployeeResponse]:
        try:
            query = _employee_query().where(Employee.guid == guid)
            result = await session.execute(query)
            row = result.first()
            return _row_to_response(row) if row else None
        except Exception as e:
            logger.error(f"Ошибка получения сотрудника по GUID {guid}: {e}")
            raise

    @staticmethod
    async def get_employee_by_id(
        session: AsyncSession,
        employee_id: str,
    ) -> Optional[EmployeeResponse]:
        try:
            employee_id = normalise_employee_id(employee_id)
            query = _employee_query().where(Employee.employee_id == employee_id)
            result = await session.execute(query)
            row = result.first()
            return _row_to_response(row) if row else None
        except Exception as e:
            logger.error(f"Ошибка получения сотрудника по ID {employee_id}: {e}")
            raise

    # ---------- batch ----------

    @staticmethod
    async def get_employees_by_ids(
        session: AsyncSession,
        employee_ids: List[str],
    ) -> List[Optional[EmployeeResponse]]:
        """
        Получить сотрудников по списку employee_id.
        Порядок результата соответствует порядку входных ID;
        для ненайденных — None.
        """
        if not employee_ids:
            return []

        try:
            normalized_ids = [normalise_employee_id(eid) for eid in employee_ids]

            query = _employee_query().where(
                Employee.employee_id.in_(normalized_ids)
            )
            result = await session.execute(query)

            # employee_id -> EmployeeResponse
            employee_map: dict[str, EmployeeResponse] = {
                employee.employee_id: _row_to_response(
                    (employee, position_name, department_name)
                )
                for employee, position_name, department_name in result.all()
            }

            return [employee_map.get(norm_id) for norm_id in normalized_ids]
        except Exception as e:
            logger.error(f"Ошибка получения сотрудников по ID {employee_ids}: {e}")
            raise

    # ---------- поиск ----------

    @staticmethod
    async def search_employees(
        session: AsyncSession,
        search_term: str,
        limit: int = 50,
    ) -> list[EmployeeResponse]:
        try:
            pattern = f"%{search_term}%"
            query = (
                _employee_query()
                .where(
                    Employee.last_name.ilike(pattern)
                    | Employee.first_name.ilike(pattern)
                    | Employee.middle_name.ilike(pattern)
                    | Employee.employee_id.ilike(pattern)
                )
                .order_by(Employee.last_name)
                .limit(limit)
            )
            result = await session.execute(query)
            return _rows_to_responses(result.all())
        except Exception as e:
            logger.error(f"Ошибка поиска сотрудников: {e}")
            raise

    @staticmethod
    async def search_employees_by_name(
        session: AsyncSession,
        q: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        middle_name: Optional[str] = None,
        limit: int = 50,
    ) -> list[EmployeeResponse]:
        try:
            conditions = []

            # Единый поиск: каждое слово q должно найтись хотя бы в одном из полей
            if q and q.strip():
                words = [w for w in q.strip().split() if w]
                for word in words:
                    pattern = f"%{word}%"
                    conditions.append(
                        or_(
                            Employee.last_name.ilike(pattern),
                            Employee.first_name.ilike(pattern),
                            Employee.middle_name.ilike(pattern),
                        )
                    )

            # Старые точечные фильтры (AND между собой и с q)
            if first_name:
                conditions.append(Employee.first_name.ilike(f"%{first_name}%"))
            if last_name:
                conditions.append(Employee.last_name.ilike(f"%{last_name}%"))
            if middle_name:
                conditions.append(Employee.middle_name.ilike(f"%{middle_name}%"))

            if not conditions:
                return []

            query = (
                _employee_query()
                .where(and_(*conditions))
                .order_by(Employee.last_name, Employee.first_name)
                .limit(limit)
            )
            result = await session.execute(query)
            return _rows_to_responses(result.all())
        except Exception as e:
            logger.error(f"Ошибка поиска сотрудников по имени: {e}")
            raise

    # ---------- count ----------

    @staticmethod
    async def get_employees_count(session: AsyncSession) -> int:
        try:
            query = select(func.count()).select_from(Employee)
            result = await session.execute(query)
            return result.scalar() or 0
        except Exception as e:
            logger.error(f"Ошибка получения количества сотрудников: {e}")
            raise