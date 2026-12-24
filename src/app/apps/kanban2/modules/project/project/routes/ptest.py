from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, Query, Form
import json
from sqlalchemy.ext.asyncio import AsyncSession

from typing import List, Optional
from fastapi.responses import FileResponse

from src.core.database.connection import get_db
from ..exceptions.project import ProjectNotFoundException
from ..schemas.project_schemas import (
    ProjectFullResponse,
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectListResponse,
    ProjectMemberAdd,
    ProjectMemberResponse,
    MemberPermissionsUpdate,
    AttachmentResponse,
    AttachmentListResponse,
    TaskBoardExport,
    TimestampResponse,
    ProjectFilter
)
from ..services.new_project_service import ProjectService

from ....user.user_auth.dependencies.user_auth import get_current_user, get_current_user_optional, get_employee_id_from_request

router = APIRouter()

def get_project_service(db: AsyncSession = Depends(get_db)) -> ProjectService:
    return ProjectService(db)


# Список проектов
@router.get("/", response_model=ProjectListResponse)
async def get_projects(
    service: ProjectService = Depends(get_project_service),
    filters: ProjectFilter = Depends(),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
):
    """
    Список проектов с пагинацией, счётчиками по статусам и фильтрами.
    """
    return await service.get_projects(skip=(page - 1) * page_size, limit=page_size, filters=filters)


# Список проектов
@router.get("/finances")
async def finances(
    filters: ProjectFilter = Depends(),
    service: ProjectService = Depends(get_project_service),
):
    """
    Список проектов с пагинацией, счётчиками по статусам и фильтрами.
    """
    return await service.get_total_financial_summary(filters=filters)

# Краткая информация о проекте
@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Получить краткую информацию о проекте по ID"""
    # Используем get_project_full_info и извлекаем базовую информацию
    project = await service.get_project(project_id)
    return project


# Полная информация о проекте
@router.get("/{project_id}/info", response_model=ProjectFullResponse)
async def get_project_full(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Получить полную информацию о проекте"""
    return await service.get_project_full_info(project_id)


# Создание проекта
@router.post("/", response_model=ProjectResponse, status_code=201)
async def create_project(
    project_data: ProjectCreate,
    service: ProjectService = Depends(get_project_service),
):
    """Создать новый проект"""
    return await service.create_project(project_data)


# Редактирование проекта
@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: int,
    project_data: ProjectUpdate,
    service: ProjectService = Depends(get_project_service),
):
    """Обновить информацию о проекте"""
    return await service.update_project(project_id, project_data)


# Мягкое удаление проекта
@router.delete("/{project_id}")
async def delete_project_soft(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Мягко удалить проект (пометить как удаленный)"""
    await service.soft_delete_project(project_id)
    return {"message": "Проект успешно помечен как удаленный"}


# Жёсткое удаление проекта
@router.delete("/{project_id}/hard")
async def delete_project_hard(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Полностью удалить проект из базы данных"""
    await service.hard_delete_project(project_id)
    return {"message": "Проект успешно удален"}


# Получить пользователей проекта
@router.get("/{project_id}/members", response_model=List[ProjectMemberResponse])
async def get_project_members(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Получить список участников проекта"""
    return await service.get_project_members(project_id)


# Добавить пользователя в проект
@router.post("/{project_id}/members", response_model=ProjectMemberResponse, status_code=201)
async def add_project_member(
    project_id: int,
    member_data: ProjectMemberAdd,
    service: ProjectService = Depends(get_project_service),
):
    """Добавить пользователя в проект"""
    return await service.add_project_member(project_id, member_data)


# Удалить пользователя из проекта
@router.delete("/{project_id}/members/{employee_id}")
async def remove_project_member(
    project_id: int,
    employee_id: str,
    service: ProjectService = Depends(get_project_service),
):
    """Удалить пользователя из проекта"""
    await service.remove_project_member(project_id, employee_id)
    return {"message": "Пользователь успешно удален из проекта"}


# Обновить права пользователя в проекте
@router.put("/{project_id}/members/{employee_id}", response_model=ProjectMemberResponse)
async def update_member_permissions(
    project_id: int,
    employee_id: str,
    permissions_data: MemberPermissionsUpdate,
    service: ProjectService = Depends(get_project_service),
):
    """Обновить права доступа пользователя в проекте"""
    return await service.update_member_permissions(project_id, employee_id, permissions_data)


# Загрузить вложение в проект
@router.post("/{project_id}/attachments/", 
            #  response_model=AttachmentResponse, 
             status_code=201)
async def upload_attachment(
    project_id: int,
    user = Depends(get_current_user_optional),
    file: UploadFile = File(...),
    metadata: Optional[str] = "{}",
    description: Optional[str] = "",

    service: ProjectService = Depends(get_project_service),
    
):
    """Загрузить файл в проект"""
    meta_dict = None
    if metadata and metadata.strip():
        try:
            meta_dict = json.loads(metadata)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Неверный формат JSON в поле metadata")
    
    try:
        return await service.upload_attachment(project_id, file,user['employee_id'],description,  meta_dict)
        pass
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка загрузки: {str(e)}")


# Получить список вложений проекта
@router.get("/{project_id}/attachments/", response_model=AttachmentListResponse)
async def get_attachments(project_id: int, db=Depends(get_db)):
    service = ProjectService(db)
    return await service.get_attachments(project_id)


# Удалить вложение из проекта
@router.delete("/{project_id}/attachments/{attachment_id}")
async def delete_attachment(
    project_id: int,
    attachment_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Удалить вложение из проекта"""
    await service.delete_attachment(project_id, attachment_id)
    return {"message": "Вложение успешно удалено"}


# Получить информацию о вложении
@router.get("/{project_id}/attachments/{attachment_id}", response_model=AttachmentResponse)
async def get_attachment_info(
    project_id: int,
    attachment_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Получить информацию о вложении"""
    return await service.get_attachment(project_id, attachment_id)


# Скачать вложение
@router.get("/{project_id}/attachments/{attachment_id}/download")
async def download_attachment(
    project_id: int,
    attachment_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Скачать файл вложения"""
    responce = await service.download_attachment(project_id, attachment_id)
    return responce


# Экспорт доски проекта
@router.get("/{project_id}/task-board/export", response_model=TaskBoardExport)
async def export_board(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Экспортировать доску проекта"""
    return await service.export_task_board(project_id)


# Временная метка проекта
@router.get("/{project_id}/timestamp", response_model=TimestampResponse)
async def get_project_timestamp(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Получить временную метку последнего изменения проекта"""
    return await service.get_project_timestamp(project_id)


# Временная метка доски задач проекта
@router.get("/{project_id}/task-board/timestamp", response_model=TimestampResponse)
async def get_task_board_timestamp(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Получить временную метку последнего изменения доски задач"""
    return await service.get_task_board_timestamp(project_id)



# Полная информация о проекте
@router.get("/{project_id}/get_fullboard")
async def get_project_full(
    project_id: int,
    service: ProjectService = Depends(get_project_service),
):
    """Получить полную информацию о проекте"""
    return await service.get_board(project_id)