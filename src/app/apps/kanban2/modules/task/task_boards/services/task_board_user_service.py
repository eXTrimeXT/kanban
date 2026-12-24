import logging
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models.TaskBoardUser import TaskBoardUser
from ..models.TaskBoard import TaskBoard
from ..schemas.task_board_user import (
    TaskBoardUserCreate,
    TaskBoardUserUpdate,
    TaskBoardUserResponse,
    TaskBoardUserWithZupInfo,
)
from ....user.user_profile.services.UserProfile_service import UserProfileService
from ..exceptions.task_boards import (
    BoardNotFoundException,
    BoardUserNotFoundException,
    ZupEmployeeNotFoundException,
    BoardUserAlreadyExistsException,
    ZupIntegrationException,
    BoardUserPersistenceException,
)

from src.core.utils.normalise_employee_id import normalise_employee_id

logger = logging.getLogger(__name__)


class TaskBoardUserService:

    # ---------- Вспомогательные ----------

    @staticmethod
    async def get_zup_employee_info(db: AsyncSession, employee_id: str):
        employee_id = normalise_employee_id(employee_id)
        zup_service = UserProfileService(db)
        try:
            return await zup_service.get_user_auth_and_zup_info(employee_id)
        except Exception as e:
            logger.exception("Ошибка ZUP для %s", employee_id)
            raise ZupIntegrationException(
                f"Ошибка получения данных ZUP для {employee_id}: {e}"
            ) from e

    @staticmethod
    async def _get_board_with_users(db: AsyncSession, board_id: int):
        stmt = (
            select(TaskBoard)
            .options(selectinload(TaskBoard.board_users))
            .where(TaskBoard.id == board_id)
        )
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    @staticmethod
    async def _get_board_id_by_project(db: AsyncSession, project_id: int) -> Optional[int]:
        query = select(TaskBoard.id).where(TaskBoard.project_id == project_id)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def _get_board_id_by_project_or_raise(db: AsyncSession, project_id: int) -> int:
        board_id = await TaskBoardUserService._get_board_id_by_project(db, project_id)
        if board_id is None:
            raise BoardNotFoundException(
                f"Доска для проекта {project_id} не найдена"
            )
        return board_id

    @staticmethod
    def _to_response(user: TaskBoardUser, project_id: int) -> TaskBoardUserResponse:
        return TaskBoardUserResponse(
            id=user.id,
            project_id=project_id,
            employee_id=user.employee_id,
            position=user.position,
            name=user.name,
            role=user.role,
            is_active=user.is_active,
            create_at=user.create_at,
            update_at=user.update_at,
            remove_at=user.remove_at,
        )

    @staticmethod
    def _enrich_with_zup(response, zup_info):
        if zup_info:
            response.last_name = zup_info.last_name
            response.first_name = zup_info.first_name
            response.middle_name = zup_info.middle_name

            if zup_info.first_name and zup_info.middle_name:
                response.initials = (
                    f"{zup_info.first_name[0].upper()}."
                    f"{zup_info.middle_name[0].upper()}."
                )
            elif zup_info.first_name:
                response.initials = zup_info.first_name[0].upper() + "."

            parts = [zup_info.last_name, zup_info.first_name, zup_info.middle_name]
            response.fio = " ".join(p for p in parts if p)
        return response

    # ---------- Чтение ----------

    @staticmethod
    async def get_by_board_and_employee(
        db: AsyncSession, board_id: int, employee_id: str
    ) -> Optional[TaskBoardUser]:
        query = select(TaskBoardUser).where(
            TaskBoardUser.board_id == board_id,
            TaskBoardUser.employee_id == employee_id,
        )
        employee_id = normalise_employee_id(employee_id)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_by_project_and_employee(
        db: AsyncSession, project_id: int, employee_id: str
    ) -> Optional[TaskBoardUserResponse]:
        employee_id = normalise_employee_id(employee_id)
        board_id = await TaskBoardUserService._get_board_id_by_project(db, project_id)
        if board_id is None:
            raise BoardNotFoundException(
                f"Доска для проекта {project_id} не найдена"
            )

        user = await TaskBoardUserService.get_by_board_and_employee(
            db, board_id, employee_id
        )
        if user is None:
            raise BoardUserNotFoundException(
                f"Пользователь {employee_id} не найден на доске проекта {project_id}"
            )

        response = TaskBoardUserService._to_response(user, project_id)
        zup_data = await TaskBoardUserService.get_zup_employee_info(db, user.employee_id)
        if zup_data and zup_data.zup_info:
            response = TaskBoardUserService._enrich_with_zup(response, zup_data.zup_info)
        return response

    @staticmethod
    async def get_by_employee(
        db: AsyncSession, employee_id: str
    ) -> List[TaskBoardUserResponse]:
        employee_id = normalise_employee_id(employee_id)
        query = (
            select(TaskBoardUser, TaskBoard.project_id)
            .join(TaskBoard, TaskBoard.id == TaskBoardUser.board_id)
            .where(TaskBoardUser.employee_id == employee_id)
        )
        result = await db.execute(query)
        return [
            TaskBoardUserService._to_response(user, project_id)
            for user, project_id in result.all()
        ]

    @staticmethod
    async def get_by_project(
        db: AsyncSession, project_id: int
    ) -> List[TaskBoardUserWithZupInfo]:
        board_id = await TaskBoardUserService._get_board_id_by_project_or_raise(
            db, project_id
        )

        query = select(TaskBoardUser).where(TaskBoardUser.board_id == board_id)
        result = await db.execute(query)
        task_board_users = result.scalars().all()

        users_with_zup: List[TaskBoardUserWithZupInfo] = []
        for task_board_user in task_board_users:
            base = TaskBoardUserService._to_response(task_board_user, project_id)
            user_data = TaskBoardUserWithZupInfo(**base.model_dump())

            try:
                zup_info_response = await TaskBoardUserService.get_zup_employee_info(
                    db, task_board_user.employee_id
                )
            except ZupIntegrationException:
                # Не валим весь список из-за одного пользователя —
                # возвращаем без ZUP-обогащения
                logger.warning(
                    "ZUP недоступен для %s, возвращаем без обогащения",
                    task_board_user.employee_id,
                )
                zup_info_response = None

            if zup_info_response and zup_info_response.zup_info:
                user_data = TaskBoardUserService._enrich_with_zup(
                    user_data, zup_info_response.zup_info
                )

            users_with_zup.append(user_data)

        return users_with_zup

    # ---------- Создание ----------

    @staticmethod
    async def create(
        db: AsyncSession, user_data: TaskBoardUserCreate
    ) -> TaskBoardUserResponse:
        zup_response = await TaskBoardUserService.get_zup_employee_info(
            db, user_data.employee_id
        )
        if not zup_response or not zup_response.zup_info:
            raise ZupEmployeeNotFoundException(
                f"Сотрудник {user_data.employee_id} не найден в ZUP"
            )

        correct_employee_id = zup_response.zup_info.employee_id

        board_id = await TaskBoardUserService._get_board_id_by_project_or_raise(
            db, user_data.project_id
        )

        existing = await TaskBoardUserService.get_by_board_and_employee(
            db, board_id, correct_employee_id
        )
        if existing:
            raise BoardUserAlreadyExistsException(
                "Пользователь уже добавлен в проект"
            )

        profile_service = UserProfileService(db)
        await profile_service.get_or_create_profile(correct_employee_id)

        board = await TaskBoardUserService._get_board_with_users(db, board_id)
        if not board:
            raise BoardNotFoundException(f"Доска id={board_id} не найдена")

        payload = user_data.model_dump(exclude={"project_id", "employee_id"})
        new_user = TaskBoardUser(employee_id=correct_employee_id, **payload)
        board.board_users.append(new_user)
        board.touch()

        try:
            await db.commit()
            await db.refresh(new_user)
            await db.refresh(board)
        except SQLAlchemyError as e:
            await db.rollback()
            raise BoardUserPersistenceException(
                f"Ошибка добавления пользователя {correct_employee_id} "
                f"на доску id={board_id}: {e}"
            ) from e

        response = TaskBoardUserService._to_response(new_user, user_data.project_id)
        response = TaskBoardUserService._enrich_with_zup(response, zup_response.zup_info)
        return response

    # ---------- Обновление ----------

    @staticmethod
    async def update(
        db: AsyncSession, user_id: int, update_data: TaskBoardUserUpdate
    ) -> TaskBoardUserResponse:
        stmt = (
            select(TaskBoardUser)
            .options(selectinload(TaskBoardUser.board))
            .where(TaskBoardUser.id == user_id)
        )
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            raise BoardUserNotFoundException(
                f"Пользователь доски id={user_id} не найден"
            )

        board = user.board
        for field, value in update_data.model_dump(exclude_unset=True).items():
            setattr(user, field, value)

        if board:
            board.touch()

        try:
            await db.commit()
            await db.refresh(user)
            if board:
                await db.refresh(board)
        except SQLAlchemyError as e:
            await db.rollback()
            raise BoardUserPersistenceException(
                f"Ошибка обновления пользователя доски id={user_id}: {e}"
            ) from e

        project_id = board.project_id if board else None
        response = TaskBoardUserService._to_response(user, project_id)

        try:
            zup_response = await TaskBoardUserService.get_zup_employee_info(
                db, user.employee_id
            )
            if zup_response and zup_response.zup_info:
                response = TaskBoardUserService._enrich_with_zup(
                    response, zup_response.zup_info
                )
        except ZupIntegrationException:
            logger.warning("ZUP недоступен для %s, ответ без обогащения", user.employee_id)

        return response

    # ---------- Удаление ----------

    @staticmethod
    async def delete(db: AsyncSession, user_id: int) -> bool:
        stmt = (
            select(TaskBoardUser)
            .options(selectinload(TaskBoardUser.board))
            .where(TaskBoardUser.id == user_id)
        )
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            raise BoardUserNotFoundException(
                f"Пользователь доски id={user_id} не найден"
            )

        board = user.board
        await db.delete(user)
        if board:
            board.touch()

        try:
            await db.commit()
            if board:
                await db.refresh(board)
        except SQLAlchemyError as e:
            await db.rollback()
            raise BoardUserPersistenceException(
                f"Ошибка удаления пользователя доски id={user_id}: {e}"
            ) from e

        return True

    @staticmethod
    async def delete_from_board(
        db: AsyncSession, project_id: int, employee_id: str
    ) -> bool:
        employee_id = normalise_employee_id(employee_id)
        board_id = await TaskBoardUserService._get_board_id_by_project_or_raise(
            db, project_id
        )

        stmt = (
            select(TaskBoardUser)
            .options(selectinload(TaskBoardUser.board))
            .where(
                TaskBoardUser.board_id == board_id,
                TaskBoardUser.employee_id == employee_id,
            )
        )
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            raise BoardUserNotFoundException(
                f"Пользователь {employee_id} не найден на доске проекта {project_id}"
            )

        board = user.board
        await db.delete(user)
        if board:
            board.touch()

        try:
            await db.commit()
            if board:
                await db.refresh(board)
        except SQLAlchemyError as e:
            await db.rollback()
            raise BoardUserPersistenceException(
                f"Ошибка удаления пользователя {employee_id} с доски проекта "
                f"{project_id}: {e}"
            ) from e

        return True