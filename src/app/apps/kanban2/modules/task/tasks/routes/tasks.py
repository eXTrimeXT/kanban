# src/app/apps/kanban2/modules/task/task/routes/tasks.py
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.connection import get_db
from ..schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskReorderRequest,
    TaskMoveRequest,
    TaskResponse,
    TaskListFilter,
)
from ..services.task_service import TaskService


router = APIRouter()


def get_service(session: AsyncSession = Depends(get_db)) -> TaskService:
    return TaskService(session)


@router.get("", response_model=list[TaskResponse])
async def list_project_tasks(
    project_id: int = Query(..., description="ID проекта"),
    service: TaskService = Depends(get_service),
    filters: TaskListFilter = Depends(),
):
    return await service.list_by_project(project_id, filters= filters)


@router.get("/by-column/{column_id}", response_model=list[TaskResponse])
async def list_column_tasks(
    column_id: int,
    project_id: int = Query(...),
    only_active: bool = Query(True),
    service: TaskService = Depends(get_service),
):
    return await service.list_by_column(column_id, project_id, only_active=only_active)


@router.post("", response_model=TaskResponse, status_code=201)
async def create_task(
    payload: TaskCreate,
    project_id: int = Query(...),
    service: TaskService = Depends(get_service),
):
    return await service.create(payload, project_id)


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    payload: TaskUpdate,
    project_id: int = Query(...),
    service: TaskService = Depends(get_service),
):
    return await service.update(task_id, payload, project_id)


@router.post("/{task_id}/move", response_model=TaskResponse)
async def move_task(
    task_id: int,
    payload: TaskMoveRequest,
    project_id: int = Query(...),
    service: TaskService = Depends(get_service),
):
    return await service.move(task_id, payload, project_id)


@router.post("/reorder", response_model=list[TaskResponse])
async def reorder_tasks(
    payload: TaskReorderRequest,
    project_id: int = Query(...),
    column_id: Optional[int] = Query(None),
    service: TaskService = Depends(get_service),
):
    return await service.reorder(payload, project_id=project_id, column_id=column_id)


@router.delete("/{task_id}", response_model=TaskResponse)
async def delete_task(
    task_id: int,
    project_id: int = Query(...),
    service: TaskService = Depends(get_service),
):
    return await service.delete(task_id, project_id)