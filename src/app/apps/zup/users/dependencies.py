from typing import Annotated
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..database.zup_connection import get_zup_db
from .services import EmployeeService
from .schemas import EmployeeResponse


# Типизированная зависимость для сессии БД ZUP
ZupDbSession = Annotated[AsyncSession, Depends(get_zup_db)]

# Зависимость для получения экземпляра сервиса
def get_employee_service(db: ZupDbSession) -> EmployeeService:
    return EmployeeService(db)

EmployeeServiceDep = Annotated[EmployeeService, Depends(get_employee_service)]


async def get_active_employee_by_id(
        service: EmployeeServiceDep,
        employee_id: str
) -> EmployeeResponse:
    """
    Зависимость для получения активного сотрудника по employee_id.
    Используется в других роутах, когда нужно гарантировать существование пользователя.
    """
    employee = await service.get_employee_by_id(employee_id=employee_id)

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Сотрудник с ID {employee_id} не найден или не активен"
        )

    return employee