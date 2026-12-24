from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from ..database.zup_connection import get_db_zup
from .services import EmployeeService
from .schemas import EmployeeResponse, EmployeesByIdsRequest, EmployeesByIdsResponse
from typing import Optional

router = APIRouter()


@router.get("/", response_model=list[EmployeeResponse])
async def get_employees(
    limit: int = Query(default=100, ge=1, le=1000, description="Количество записей"),
    offset: int = Query(default=0, ge=0, description="Смещение"),
    db: AsyncSession = Depends(get_db_zup)
):
    """
    Получить список сотрудников с пагинацией
    """
    try:
        employees = await EmployeeService.get_all_employees(
            session=db,
            limit=limit,
            offset=offset
        )
        return employees
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка получения данных: {str(e)}")


@router.get("/count")
async def get_employees_count(db: AsyncSession = Depends(get_db_zup)):
    """
    Получить общее количество сотрудников
    """
    try:
        count = await EmployeeService.get_employees_count(session=db)
        return {"total": count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@router.get("/{guid}", response_model=EmployeeResponse)
async def get_employee_by_guid(
    guid: str,
    db: AsyncSession = Depends(get_db_zup)
):
    """
    Получить сотрудника по GUID
    """
    try:
        employee = await EmployeeService.get_employee_by_guid(
            session=db,
            guid=guid
        )
        
        if not employee:
            raise HTTPException(status_code=404, detail="Сотрудник не найден")
        
        return employee
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@router.get("/id/{employee_id}", response_model=EmployeeResponse)
async def get_employee_by_id(
    employee_id: str,
    db: AsyncSession = Depends(get_db_zup)
):
    """
    Получить сотрудника по employee_id
    """
    try:
        employee = await EmployeeService.get_employee_by_id(
            session=db,
            employee_id=employee_id
        )
        
        if not employee:
            raise HTTPException(status_code=404, detail="Сотрудник не найден")
        
        return employee
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")


@router.get("/id/{employee_id}/join", response_model=EmployeeResponse)
async def get_employee_by_id_join(
    employee_id: str,
    db: AsyncSession = Depends(get_db_zup)
):
    """
    Получить сотрудника по employee_id
    """
    try:
        employee = await EmployeeService.get_employee_by_id_join(
            session=db,
            employee_id=employee_id
        )
        
        if not employee:
            raise HTTPException(status_code=404, detail="Сотрудник не найден")
        
        return employee
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")

@router.get("/search/", response_model=list[EmployeeResponse])
async def search_employees(
    q: str = Query(..., min_length=1, description="Поисковый запрос"),
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db_zup)
):
    """
    Поиск сотрудников по ФИО или ID
    """
    try:
        employees = await EmployeeService.search_employees(
            session=db,
            search_term=q,
            limit=limit
        )
        return employees
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка поиска: {str(e)}")


@router.get("/search/by-name", response_model=list[EmployeeResponse])
async def search_employees_by_name(
    first_name: Optional[str] = Query(None, description="Имя"),
    last_name: Optional[str] = Query(None, description="Фамилия"),
    middle_name: Optional[str] = Query(None, description="Отчество"),
    limit: int = Query(default=50, ge=1, le=100, description="Количество результатов"),
    db: AsyncSession = Depends(get_db_zup)
):
    """
    Поиск сотрудников по имени, фамилии и/или отчеству
    
    Можно использовать один или несколько параметров одновременно.
    Все переданные параметры объединяются через AND.
    
    Примеры:
    - /search/by-name?first_name=Иван
    - /search/by-name?last_name=Петров
    - /search/by-name?first_name=Иван&last_name=Петров
    """
    # Проверяем, что хотя бы один параметр передан
    if not any([first_name, last_name, middle_name]):
        raise HTTPException(
            status_code=400, 
            detail="Необходимо указать хотя бы один параметр: first_name, last_name или middle_name"
        )
    
    try:
        employees = await EmployeeService.search_employees_by_name(
            session=db,
            first_name=first_name,
            last_name=last_name,
            middle_name=middle_name,
            limit=limit
        )
        return employees
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка поиска: {str(e)}")



@router.post(
    "/by-ids",
    response_model=EmployeesByIdsResponse,
    summary="Получить сотрудников по списку ID"
)
async def get_employees_by_ids(
    payload: EmployeesByIdsRequest,
    db: AsyncSession = Depends(get_db_zup),
):
    """
    Получить сотрудников по списку employee_id.

    Возвращает только найденных сотрудников. Ненайденные ID в ответ не попадают.
    """
    try:
        employees = await EmployeeService.get_employees_by_ids(
            session=db,
            employee_ids=payload.employee_ids,
        )
        return EmployeesByIdsResponse(employees=employees)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка: {str(e)}")