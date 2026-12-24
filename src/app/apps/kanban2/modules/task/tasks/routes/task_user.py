from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.connection import get_db
from ..services.task_user_service import TaskUserService
from ..schemas.task_user import (
    TaskUserCreate,
    TaskUserUpdate,
    TaskUserResponse,
    TaskUserListResponse,
)

router = APIRouter(
    # prefix="/task-users",
    # tags=["Task Users"],
    responses={404: {"description": "Not found"}},
)


def get_task_user_service(db: AsyncSession = Depends(get_db)) -> TaskUserService:
    """Dependency для получения сервиса TaskUser."""
    return TaskUserService(db=db)


@router.post(
    "/",
    response_model=TaskUserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Назначить пользователя на задачу",
    description="Создает связь между пользователем и задачей с указанной ролью"
)
async def create_assignment(
    assignment_data: TaskUserCreate,
    service: TaskUserService = Depends(get_task_user_service)
):
    """
    Назначить пользователя на задачу.
    
    - **task_id**: ID задачи
    - **employee_id**: ID сотрудника
    - **role**: Роль пользователя (executor, observer, reviewer)
    """
    try:
        return await service.create_assignment(assignment_data)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get(
    "/task/{task_id}",
    response_model=TaskUserListResponse,
    summary="Получить пользователей задачи",
    description="Возвращает список всех пользователей, назначенных на задачу"
)
async def get_task_assignments(
    task_id: int,
    active_only: bool = True,
    service: TaskUserService = Depends(get_task_user_service)
):
    """
    Получить всех пользователей, назначенных на задачу.
    
    - **task_id**: ID задачи
    - **active_only**: Только активные назначения
    """
    assignments = await service.get_assignments_by_task(task_id, active_only)
    return TaskUserListResponse(
        items=assignments,
        total=len(assignments)
    )


@router.get(
    "/user/{employee_id}",
    response_model=TaskUserListResponse,
    summary="Получить задачи пользователя",
    description="Возвращает список всех задач, назначенных на пользователя"
)
async def get_user_assignments(
    employee_id: str,
    active_only: bool = True,
    service: TaskUserService = Depends(get_task_user_service)
):
    """
    Получить все задачи, назначенные на пользователя.
    
    - **employee_id**: ID сотрудника
    - **active_only**: Только активные назначения
    """
    assignments = await service.get_assignments_by_user(employee_id, active_only)
    return TaskUserListResponse(
        items=assignments,
        total=len(assignments)
    )


@router.get(
    "/{task_id}/{employee_id}",
    response_model=TaskUserResponse,
    summary="Получить конкретное назначение",
    description="Возвращает информацию о назначении конкретного пользователя на задачу"
)
async def get_assignment(
    task_id: int,
    employee_id: str,
    service: TaskUserService = Depends(get_task_user_service)
):
    """
    Получить конкретное назначение пользователя на задачу.
    
    - **task_id**: ID задачи
    - **employee_id**: ID сотрудника
    """
    assignment = await service.get_assignment(task_id, employee_id)
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Назначение пользователя {employee_id} на задачу {task_id} не найдено"
        )
    
    return assignment


@router.patch(
    "/{task_id}/{employee_id}",
    response_model=TaskUserResponse,
    summary="Обновить назначение",
    description="Обновляет роль или статус назначения пользователя на задачу"
)
async def update_assignment(
    task_id: int,
    employee_id: str,
    update_data: TaskUserUpdate,
    service: TaskUserService = Depends(get_task_user_service)
):
    """
    Обновить назначение пользователя на задачу.
    
    - **task_id**: ID задачи
    - **employee_id**: ID сотрудника
    - **role**: Новая роль (опционально)
    - **is_active**: Статус активности (опционально)
    """
    assignment = await service.update_assignment(task_id, employee_id, update_data)
    
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Назначение пользователя {employee_id} на задачу {task_id} не найдено"
        )
    
    return assignment


@router.delete(
    "/{task_id}/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить назначение",
    description="Удаляет назначение пользователя с задачи (мягкое удаление по умолчанию)"
)
async def remove_assignment(
    task_id: int,
    employee_id: str,
    soft_delete: bool = True,
    service: TaskUserService = Depends(get_task_user_service)
):
    """
    Удалить назначение пользователя с задачи.
    
    - **task_id**: ID задачи
    - **employee_id**: ID сотрудника
    - **soft_delete**: Мягкое удаление (деактивация) или жесткое
    """
    success = await service.remove_assignment(task_id, employee_id, soft_delete)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Назначение пользователя {employee_id} на задачу {task_id} не найдено"
        )


@router.post(
    "/{task_id}/bulk-assign",
    response_model=list[TaskUserResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Массовое назначение пользователей",
    description="Назначает нескольких пользователей на задачу одновременно"
)
async def bulk_assign_users(
    task_id: int,
    employee_ids: list[str],
    role: str = "executor",
    service: TaskUserService = Depends(get_task_user_service)
):
    """
    Массово назначить пользователей на задачу.
    
    - **task_id**: ID задачи
    - **employee_ids**: Список ID сотрудников
    - **role**: Роль для всех назначений
    """
    if not employee_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Список employee_ids не может быть пустым"
        )
    
    return await service.bulk_assign_users(task_id, employee_ids, role)