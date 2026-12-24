from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.connection import get_db
from ..exceptions.task_boards import BoardNotFoundException
from ..schemas.task_board import (
    TaskBoardCreate,
    TaskBoardUpdate,
    TaskBoardResponse,
    TaskBoardListResponse,
)
from ..services.task_board_service import TaskBoardService

router = APIRouter()


def get_task_board_service(db: AsyncSession = Depends(get_db)) -> TaskBoardService:
    return TaskBoardService(db)


@router.get("/", response_model=TaskBoardListResponse)
async def get_boards(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    is_active: bool | None = Query(None),
    project_id: int | None = Query(None),
    service: TaskBoardService = Depends(get_task_board_service),
):
    boards, total = await service.get_boards(
        page=page, page_size=page_size, is_active=is_active, project_id=project_id
    )
    return TaskBoardListResponse(
        items=[TaskBoardResponse.model_validate(b) for b in boards],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{board_id}", response_model=TaskBoardResponse)
async def get_board(
    board_id: int,
    service: TaskBoardService = Depends(get_task_board_service),
):
    # get_board_by_id возвращает Optional — проверка нужна
    board = await service.get_board_by_id(board_id)
    if not board:
        raise BoardNotFoundException(f"Доска id={board_id} не найдена")
    return TaskBoardResponse.model_validate(board)


@router.get("/by-project/{project_id}", response_model=TaskBoardResponse)
async def get_board_by_project(
    project_id: int,
    service: TaskBoardService = Depends(get_task_board_service),
):
    board = await service.get_board_by_project_id(project_id)
    if not board:
        raise BoardNotFoundException(
            f"Доска для проекта {project_id} не найдена"
        )
    return TaskBoardResponse.model_validate(board)


@router.post("/", response_model=TaskBoardResponse, status_code=201)
async def create_board(
    board_data: TaskBoardCreate,
    service: TaskBoardService = Depends(get_task_board_service),
):
    # сервис бросает BoardAlreadyExistsException / BoardPersistenceException
    board = await service.create_board(board_data)
    return TaskBoardResponse.model_validate(board)


@router.patch("/{board_id}", response_model=TaskBoardResponse)
async def patch_board(
    board_id: int,
    board_data: TaskBoardUpdate,
    service: TaskBoardService = Depends(get_task_board_service),
):
    # сервис бросает BoardNotFoundException
    board = await service.update_board(board_id, board_data)
    return TaskBoardResponse.model_validate(board)


@router.delete("/{board_id}")
async def delete_board(
    board_id: int,
    hard: bool = Query(False),
    service: TaskBoardService = Depends(get_task_board_service),
):
    if hard:
        await service.hard_delete_board(board_id)
    else:
        await service.delete_board(board_id)
    return {"message": "Доска задач успешно удалена"}


@router.patch("/{board_id}/touch")
async def touch_board(
    board_id: int,
    service: TaskBoardService = Depends(get_task_board_service),
):
    # сервис бросает BoardNotFoundException
    return await service.touch_board(board_id)


@router.get("/{board_id}/check_update")
async def check_update(
    board_id: int,
    service: TaskBoardService = Depends(get_task_board_service),
):
    # сервис бросает BoardNotFoundException
    return await service.get_last_activity_at(board_id)


from ...task_column.schemas.task_column import TaskColumnResponse
@router.get("/boards/{board_id}/columns", response_model=list[TaskColumnResponse])
async def list_board_columns(
    board_id: int,
    service: TaskBoardService = Depends(get_task_board_service),
):
    columns = await service.ensure_default_column(board_id)
    return [TaskColumnResponse.model_validate(c) for c in columns]