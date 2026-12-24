from typing import Optional

from fastapi import APIRouter, Depends, Query, status, Path
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.connection import get_db
from ..schemas.task_column import (
    TaskColumnCreate,
    TaskColumnUpdate,
    TaskColumnResponse,
    TaskColumnReorderRequest,
)
from ..services.task_column_service import TaskColumnService

router = APIRouter()


def get_service(db: AsyncSession = Depends(get_db)) -> TaskColumnService:
    return TaskColumnService(db)


# ---------- Reorder (объявляем ДО /{column_id}) ----------
@router.post(
    "/{project_id}/task_columns/reorder",
    response_model=list[TaskColumnResponse],
)
async def reorder_columns(
    payload: TaskColumnReorderRequest,
    project_id: int = Path(..., description="ID проекта"),
    service: TaskColumnService = Depends(get_service),
):
    """
    Массовое обновление order_index.
    Все id должны принадлежать одной доске проекта.
    """
    return await service.reorder(project_id=project_id, payload=payload)


# ---------- List ----------
@router.get("/{project_id}/task_columns/", response_model=list[TaskColumnResponse])
async def list_columns(
    project_id: int = Path(..., description="ID проекта"),
    only_active: bool = Query(True, description="Только активные"),
    service: TaskColumnService = Depends(get_service),
):
    return await service.list_columns(
        project_id=project_id,
        only_active=only_active,
    )


# ---------- Get ----------
@router.get("/{project_id}/task_columns/{column_id}", response_model=TaskColumnResponse)
async def get_column(
    project_id: int = Path(..., description="ID проекта"),
    column_id: int = Path(..., description="ID колонки"),
    service: TaskColumnService = Depends(get_service),
):
    return await service.get_by_id(column_id, )


# ---------- Create ----------
@router.post(
    "/{project_id}/task_columns/",
    response_model=TaskColumnResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_column(
    payload: TaskColumnCreate,
    project_id: int = Path(..., description="ID проекта"),
    service: TaskColumnService = Depends(get_service),
):
    return await service.create(payload, project_id=project_id)


# ---------- Update ----------
@router.patch("/{project_id}/task_columns/{column_id}", response_model=TaskColumnResponse)
async def update_column(
    payload: TaskColumnUpdate,
    project_id: int = Path(..., description="ID проекта"),
    column_id: int = Path(..., description="ID колонки"),
    service: TaskColumnService = Depends(get_service),
):
    return await service.update(column_id, payload)


# ---------- Delete ----------
@router.delete(
    "/{project_id}/task_columns/{column_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_column(
    project_id: int = Path(..., description="ID проекта"),
    column_id: int = Path(..., description="ID колонки"),
    hard: bool = Query(False, description="Полное удаление (по умолчанию — soft delete)"),
    service: TaskColumnService = Depends(get_service),
):
    await service.delete(column_id, hard=hard,)
    
    
@router.post(
    "/{project_id}/task_columns/{column_id}/move",
    response_model=TaskColumnResponse,
    status_code=status.HTTP_201_CREATED,
    
)
async def move_column(
    project_id: int = Path(..., description="ID проекта"),
    column_id: int = Path(..., description="ID колонки"),
    service: TaskColumnService = Depends(get_service),
    new_order_index: int = 0
):
    return await service.move(project_id, column_id, new_order_index)