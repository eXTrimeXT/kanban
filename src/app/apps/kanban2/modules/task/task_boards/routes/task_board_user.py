from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from src.core.database.connection import get_db
from ..schemas.task_board_user import (
    TaskBoardUserCreate,
    TaskBoardUserUpdate,
    TaskBoardUserResponse,
)
from ..services.task_board_user_service import TaskBoardUserService
from ..exceptions.task_boards import BoardUserNotFoundException

router = APIRouter()


@router.get("/project/{project_id}", response_model=List[TaskBoardUserResponse])
async def get_board_users(
    project_id: int, db: AsyncSession = Depends(get_db)
):
    # сервис бросает BoardNotFoundException, если доски нет
    return await TaskBoardUserService.get_by_project(db, project_id)


@router.get("/employee/{employee_id}", response_model=List[TaskBoardUserResponse])
async def get_user_boards(
    employee_id: str, db: AsyncSession = Depends(get_db)
):
    return await TaskBoardUserService.get_by_employee(db, employee_id)


@router.get("/{board_id}/{employee_id}", response_model=TaskBoardUserResponse)
async def get_user_in_board(
    board_id: int, employee_id: str, db: AsyncSession = Depends(get_db)
):
    user = await TaskBoardUserService.get_by_board_and_employee(
        db, board_id, employee_id
    )
    if not user:
        raise BoardUserNotFoundException(
            f"Пользователь {employee_id} не найден на доске id={board_id}"
        )
    return user


@router.post("/", response_model=TaskBoardUserResponse, status_code=status.HTTP_201_CREATED)
async def create_board_user(
    user_data: TaskBoardUserCreate, db: AsyncSession = Depends(get_db)
):
    # сервис бросает ZupEmployeeNotFoundException / BoardNotFoundException /
    # BoardUserAlreadyExistsException / BoardUserPersistenceException
    return await TaskBoardUserService.create(db, user_data)


@router.put("/{user_id}", response_model=TaskBoardUserResponse)
async def update_board_user(
    user_id: int, update_data: TaskBoardUserUpdate, db: AsyncSession = Depends(get_db)
):
    # сервис бросает BoardUserNotFoundException
    return await TaskBoardUserService.update(db, user_id, update_data)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_board_user_by_id(
    user_id: int, db: AsyncSession = Depends(get_db)
):
    # сервис бросает BoardUserNotFoundException
    await TaskBoardUserService.delete(db, user_id)


@router.delete("/{project_id}/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_board_user_from_board(
    project_id: int, employee_id: str, db: AsyncSession = Depends(get_db)
):
    # сервис бросает BoardNotFoundException / BoardUserNotFoundException
    await TaskBoardUserService.delete_from_board(db, project_id, employee_id)