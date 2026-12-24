from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.connection import get_db
from ..exceptions.project import ProjectNotFoundException
from ..schemas._project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectListResponse,
)
from ..services._project_service import ProjectService

router = APIRouter()


def get_project_service(db: AsyncSession = Depends(get_db)) -> ProjectService:
    return ProjectService(db)


@router.get("/", response_model=ProjectListResponse)
async def get_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    is_active: bool | None = Query(None),
    service: ProjectService = Depends(get_project_service),
):
    projects, total = await service.get_projects(
        page=page, page_size=page_size, is_active=is_active
    )
    return ProjectListResponse(
        items=[ProjectResponse.model_validate(p) for p in projects],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    # сервис вернёт None (get_project_by_id) — проверка нужна,
    # т.к. это read-метод без бросания
    # project = await service.get_project_by_id(project_id)
    project = await service.get_project_by_id_big(project_id)
    if not project:
        raise ProjectNotFoundException(f"Проект id={project_id} не найден")
    return ProjectResponse.model_validate(project)


@router.get("/{project_id}/full-info")
async def get_project_full_info(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    # сервис сам бросает ProjectNotFoundException
    return await service.get_full_project_info(project_id)


@router.post("/", response_model=ProjectResponse, status_code=201)
async def create_project(
    project_data: ProjectCreate,
    service: ProjectService = Depends(get_project_service),
):
    # сервис бросает InvalidDateFormatException / ProjectPersistenceException /
    # ProjectBoardCreationFailedException — ловит глобальный handler
    project = await service.create_project(project_data)
    return ProjectResponse.model_validate(project)


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    service: ProjectService = Depends(get_project_service),
):
    # сервис бросает ProjectNotFoundException
    project = await service.update_project(project_id, project_data)
    return ProjectResponse.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def patch_project(
    project_id: int,
    project_data: ProjectUpdate,
    service: ProjectService = Depends(get_project_service),
):
    project = await service.update_project(project_id, project_data)
    return ProjectResponse.model_validate(project)


@router.delete("/{project_id}")
async def delete_project(
    project_id: int,
    hard: bool = Query(False),
    service: ProjectService = Depends(get_project_service),
):
    if hard:
        await service.hard_delete_project(project_id)
    else:
        await service.delete_project(project_id)
    return {"message": "Проект успешно удален"}

