from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.app.apps.zup.database.zup_connection import get_db_zup
from src.app.apps.zup.users.dependencies import get_employee_by_id, AsyncSessionDep
from ..models.TaskUser import TaskUser
from ..schemas.task_user import TaskUserCreate, TaskUserUpdate, TaskUserResponse
from src.app.apps.kanban2.modules.user.user_profile.models.UserProfile import UserProfile
from ..models.Task import Task

from fastapi import HTTPException, status, Depends
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from src.core.utils.normalise_employee_id import normalise_employee_id


class TaskUserService:
    """Сервис для управления связями пользователей с задачами."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_assignment(
            self,
            task_user_data: TaskUserCreate,
    ) -> TaskUserResponse:
        """
        Назначить пользователя на задачу.

        Проверки:
        1. Задача существует и активна.
        2. Пользователь существует.
        3. Пользователь является активным участником доски задачи.
        4. Связь task↔employee ещё не активна.
        """
        employee_id = normalise_employee_id(task_user_data.employee_id)

        # 1. Задача
        task = (
            await self.db.execute(
                select(Task).where(
                    Task.id == task_user_data.task_id,
                    Task.is_active == True,  # noqa: E712
                )
            )
        ).scalar_one_or_none()
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Задача с ID {task_user_data.task_id} не найдена или неактивна",
            )

        # 2. Пользователь
        user_exists = (
            await self.db.execute(
                select(UserProfile.employee_id).where(
                    UserProfile.employee_id == employee_id
                )
            )
        ).scalar_one_or_none()
        if user_exists is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Пользователь с ID {employee_id} не найден",
            )

        # 3. Участник доски
        from ...task_boards.models.TaskBoardUser import TaskBoardUser

        board_user = (
            await self.db.execute(
                select(TaskBoardUser).where(
                    TaskBoardUser.board_id == task.board_id,
                    TaskBoardUser.employee_id == employee_id,
                    TaskBoardUser.is_active == True,  # noqa: E712
                )
            )
        ).scalar_one_or_none()
        if board_user is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Пользователь {employee_id} не является участником доски "
                    f"{task.board_id} (задача {task.id})"
                ),
            )

        # 4. Дубликат активной связи
        existing = (
            await self.db.execute(
                select(TaskUser).where(
                    TaskUser.task_id == task.id,
                    TaskUser.employee_id == employee_id,
                    TaskUser.is_active == True,  # noqa: E712
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Пользователь {employee_id} уже назначен на задачу {task.id}",
            )

        # 5. Создание
        task_user = TaskUser(
            task_id=task.id,
            employee_id=employee_id,
            role=task_user_data.role,
            assigned_at=datetime.now(timezone.utc),
            is_active=True,
        )
        self.db.add(task_user)

        try:
            await self.db.flush()
            await self.db.commit()
            await self.db.refresh(task_user)
        except IntegrityError as e:
            await self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Пользователь {employee_id} уже назначен на задачу {task.id}",
            ) from e
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Ошибка назначения пользователя {employee_id} на задачу {task.id}",
            ) from e

        return TaskUserResponse.model_validate(task_user)

    async def get_assignments_by_task(
            self,
            task_id: int,
            active_only: bool = True
    ) -> list[TaskUserResponse]:
        """
        Получить всех пользователей, назначенных на задачу.

        Args:
            task_id: ID задачи
            active_only: Только активные назначения

        Returns:
            list[TaskUserResponse]: Список назначений
        """
        stmt = (
            (select(TaskUser)
             .where(TaskUser.task_id == task_id))
            .options(selectinload(TaskUser.user))
        )

        if active_only:
            stmt = stmt.where(TaskUser.is_active == True)

        stmt = stmt.order_by(TaskUser.assigned_at)

        result = await self.db.execute(stmt)
        assignments = result.scalars().all()


        # return [TaskUserResponse.model_validate(a) for a in assignments]
        # Создаем ответы с ФИО
        responses = []
        for assignment in assignments:
            employee = await get_employee_by_id(AsyncSessionDep, assignment.employee_id)
            full_name_ru = f"{employee.last_name} {employee.first_name} {employee.middle_name}"

            response_data = {
                "id": assignment.id,
                "task_id": assignment.task_id,
                "employee_id": assignment.employee_id,
                "full_name_ru": full_name_ru if full_name_ru else "sadasd",
                "role": assignment.role,
                "assigned_at": assignment.assigned_at,
                "is_active": assignment.is_active,
                "remove_at": assignment.remove_at,
            }
            responses.append(TaskUserResponse(**response_data))

        return responses


    async def get_assignments_by_user(
            self,
            employee_id: str,
            active_only: bool = True
    ) -> list[TaskUserResponse]:
        """
        Получить все задачи, назначенные на пользователя.

        Args:
            employee_id: ID сотрудника
            active_only: Только активные назначения

        Returns:
            list[TaskUserResponse]: Список назначений
        """
        employee_id = normalise_employee_id(employee_id)
        stmt = select(TaskUser).where(TaskUser.employee_id == employee_id)

        if active_only:
            stmt = stmt.where(TaskUser.is_active == True)

        stmt = stmt.order_by(TaskUser.assigned_at.desc())

        result = await self.db.execute(stmt)
        assignments = result.scalars().all()

        return [TaskUserResponse.model_validate(a) for a in assignments]

    async def get_assignment(
            self,
            task_id: int,
            employee_id: str
    ) -> Optional[TaskUserResponse]:
        """
        Получить конкретное назначение пользователя на задачу.

        Args:
            task_id: ID задачи
            employee_id: ID сотрудника

        Returns:
            Optional[TaskUserResponse]: Назначение или None
        """
        employee_id = normalise_employee_id(employee_id)
        stmt = select(TaskUser).where(
            TaskUser.task_id == task_id,
            TaskUser.employee_id == employee_id
        )

        result = await self.db.execute(stmt)
        assignment = result.scalar_one_or_none()

        if assignment:
            return TaskUserResponse.model_validate(assignment)
        return None

    async def update_assignment(
            self,
            task_id: int,
            employee_id: str,
            update_data: TaskUserUpdate
    ) -> Optional[TaskUserResponse]:
        """
        Обновить назначение пользователя на задачу.

        Args:
            task_id: ID задачи
            employee_id: ID сотрудника
            update_data: Данные для обновления

        Returns:
            Optional[TaskUserResponse]: Обновленное назначение или None
        """
        # Находим существующее назначение
        employee_id = normalise_employee_id(employee_id)
        stmt = select(TaskUser).where(
            TaskUser.task_id == task_id,
            TaskUser.employee_id == employee_id
        )
        result = await self.db.execute(stmt)
        assignment = result.scalar_one_or_none()

        if not assignment:
            return None

        # Обновляем поля
        update_dict = update_data.model_dump(exclude_unset=True)

        if 'role' in update_dict:
            assignment.role = update_dict['role']

        if 'is_active' in update_dict:
            assignment.is_active = update_dict['is_active']
            if not update_dict['is_active']:
                assignment.remove_at = datetime.now(timezone.utc)
            else:
                assignment.remove_at = None

        await self.db.flush()
        await self.db.commit()
        await self.db.refresh(assignment)

        return TaskUserResponse.model_validate(assignment)

    async def remove_assignment(
            self,
            task_id: int,
            employee_id: str,
            soft_delete: bool = True
    ) -> bool:
        """
        Удалить назначение пользователя с задачи.

        Args:
            task_id: ID задачи
            employee_id: ID сотрудника
            soft_delete: Мягкое удаление (деактивация) или жесткое

        Returns:
            bool: True если удаление прошло успешно
        """
        employee_id = normalise_employee_id(employee_id)
        stmt = select(TaskUser).where(
            TaskUser.task_id == task_id,
            TaskUser.employee_id == employee_id,
            TaskUser.is_active == True
        )
        result = await self.db.execute(stmt)
        assignment = result.scalar_one_or_none()

        if not assignment:
            return False

        if soft_delete:
            # Мягкое удаление - деактивируем
            assignment.is_active = False
            assignment.remove_at = datetime.now(timezone.utc)
            await self.db.flush()
        else:
            # Жесткое удаление
            await self.db.delete(assignment)
            await self.db.flush()
        await self.db.commit()
        return True

    async def bulk_assign_users(
            self,
            task_id: int,
            employee_ids: list[str],
            role: str = "executor"
    ) -> list[TaskUserResponse]:
        """
        Массово назначить пользователей на задачу.

        Args:
            task_id: ID задачи
            employee_ids: Список ID сотрудников
            role: Роль для всех назначений

        Returns:
            list[TaskUserResponse]: Список созданных назначений
        """
        created_assignments = []
        employee_ids = [normalise_employee_id(employee_id) for employee_id in employee_ids]
        for employee_id in employee_ids:
            try:
                assignment_data = TaskUserCreate(
                    task_id=task_id,
                    employee_id=employee_id,
                    role=role
                )
                assignment = await self.create_assignment(assignment_data)
                created_assignments.append(assignment)
            except ValueError:
                # Пропускаем уже назначенных или несуществующих
                continue

        return created_assignments
