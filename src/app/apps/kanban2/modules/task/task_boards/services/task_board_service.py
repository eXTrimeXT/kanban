from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, func, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from ..models.TaskBoard import TaskBoard
from ..schemas.task_board import TaskBoardCreate, TaskBoardUpdate
from ..exceptions.task_boards import (
    BoardNotFoundException,
    BoardAlreadyExistsException,
    BoardPersistenceException,
)


class TaskBoardService:
    """Сервис для работы с досками задач."""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def get_board_by_id(self, board_id: int) -> Optional[TaskBoard]:
        query = (
            select(TaskBoard)
            .options(
                # selectinload(TaskBoard.columns),
                selectinload(TaskBoard.board_users),
                joinedload(TaskBoard.project),
            )
            .where(TaskBoard.id == board_id)
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_board_by_project_id(self, project_id: int) -> Optional[TaskBoard]:
        query = (
            select(TaskBoard)
            .options(
                selectinload(TaskBoard.columns),
                selectinload(TaskBoard.board_users),
            )
            .where(TaskBoard.project_id == project_id)
        )
        result = await self.db.execute(query)
        board = result.scalar_one_or_none()

        if board is None:
            return None                    # ← доски нет — не трогаем default-колонку

        await self.ensure_default_column(board_id=board.id)
        await self.db.commit()
        return board

    async def get_boards(
        self,
        page: int = 1,
        page_size: int = 10,
        is_active: Optional[bool] = None,
        project_id: Optional[int] = None,
    ) -> tuple[list[TaskBoard], int]:
        query = select(TaskBoard)
        count_query = select(func.count()).select_from(TaskBoard)

        if is_active is not None:
            query = query.where(TaskBoard.is_active == is_active)
            count_query = count_query.where(TaskBoard.is_active == is_active)

        if project_id is not None:
            query = query.where(TaskBoard.project_id == project_id)
            count_query = count_query.where(TaskBoard.project_id == project_id)

        total = (await self.db.execute(count_query)).scalar()

        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(TaskBoard.create_at.desc())

        boards = (await self.db.execute(query)).scalars().all()
        return list(boards), total

    async def create_board(self, board_data: TaskBoardCreate) -> TaskBoard:
        existing = await self.get_board_by_project_id(board_data.project_id)
        if existing:
            raise BoardAlreadyExistsException(
                f"Доска для проекта {board_data.project_id} уже существует"
            )

        board = TaskBoard(
            project_id=board_data.project_id,
            name=board_data.name,
            description=board_data.description,
            is_active=True,
        )
        self.db.add(board)

        try:
            await self.db.flush()          # ← без аргумента! id проставится
            if board.id is None:
                raise BoardPersistenceException(
                    "Не удалось получить id доски после flush()"
                )
            await self.ensure_default_column(board_id=board.id)
            await self.db.commit()
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise BoardPersistenceException(
                f"Ошибка создания доски для проекта {board_data.project_id}: {e}"
            ) from e

        return board

    async def update_board(
        self, board_id: int, board_data: TaskBoardUpdate
    ) -> TaskBoard:
        board = await self.get_board_by_id(board_id)
        if not board:
            raise BoardNotFoundException(f"Доска id={board_id} не найдена")

        if board_data.name is not None:
            board.name = board_data.name
        if board_data.description is not None:
            board.description = board_data.description
        if board_data.is_active is not None:
            board.is_active = board_data.is_active

        try:
            await self.db.commit()
            await self.db.refresh(board)
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise BoardPersistenceException(
                f"Ошибка обновления доски id={board_id}: {e}"
            ) from e

        return board

    async def update_last_activity(self, board_id: int) -> bool:
        board = await self.get_board_by_id(board_id)
        if not board:
            raise BoardNotFoundException(f"Доска id={board_id} не найдена")

        board.last_activity_at = datetime.now(timezone.utc)

        try:
            await self.db.commit()
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise BoardPersistenceException(
                f"Ошибка обновления активности доски id={board_id}: {e}"
            ) from e

        return True

    async def delete_board(self, board_id: int) -> bool:
        board = await self.get_board_by_id(board_id)
        if not board:
            raise BoardNotFoundException(f"Доска id={board_id} не найдена")

        board.is_active = False
        board.remove_at = datetime.now(timezone.utc)

        try:
            await self.db.commit()
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise BoardPersistenceException(
                f"Ошибка мягкого удаления доски id={board_id}: {e}"
            ) from e

        return True

    async def hard_delete_board(self, board_id: int) -> bool:
        board = await self.get_board_by_id(board_id)
        if not board:
            raise BoardNotFoundException(f"Доска id={board_id} не найдена")

        await self.db.delete(board)

        try:
            await self.db.commit()
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise BoardPersistenceException(
                f"Ошибка жёсткого удаления доски id={board_id}: {e}"
            ) from e

        return True

    async def touch_board(self, board_id: int) -> datetime:
        board = await self.get_board_by_id(board_id)
        if not board:
            raise BoardNotFoundException(f"Доска id={board_id} не найдена")

        board.touch()

        try:
            await self.db.commit()
            await self.db.refresh(board)
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise BoardPersistenceException(
                f"Ошибка touch доски id={board_id}: {e}"
            ) from e

        return board.last_activity_at

    async def get_last_activity_at(self, board_id: int) -> dict:
        board = await self.get_board_by_id(board_id)
        if not board:
            raise BoardNotFoundException(f"Доска id={board_id} не найдена")

        return {"last_activity_at": board.last_activity_at}
    
    
    async def ensure_default_column(self, board_id: int) -> list:
        """
        Гарантирует, что у доски есть ровно одна default-колонка.
        Возвращает актуальный список колонок доски (включая неактивные),
        упорядоченный по order_index, id.
        """
        from ...task_column.models.TaskColumn import TaskColumn
        from ...task_column.services.task_column_service import (
            TaskColumnService,
            TaskColumnCreate,
        )

        # 1. Доска
        board = await self.get_board_by_id(board_id)
        if not board:
            raise BoardNotFoundException(f"Доска id={board_id} не найдена")

        # 2. Все колонки доски (включая неактивные — default может быть скрыт)
        stmt = (
            select(TaskColumn)
            .where(TaskColumn.board_id == board_id)
            .order_by(TaskColumn.order_index, TaskColumn.id)
        )
        columns = list((await self.db.execute(stmt)).scalars().all())

        defaults = [c for c in columns if c.is_default]

        # 3. Нет ни одной — создаём
        if not defaults:
            svc = TaskColumnService(self.db)
            created = await svc.create(
                payload = TaskColumnCreate(
                    name="ToDo",
                    is_default=True,
                    is_active=True,
                    color="#999999",
                    description="Запланировано",
                    is_final=False,
                    order_index=0,          # 0 -> авто-инкремент в сервисе
                ),
                project_id=board.project_id,
            )
            # Перечитываем, чтобы вернуть свежий список
            columns = list(
                (
                    await self.db.execute(
                        select(TaskColumn)
                        .where(TaskColumn.board_id == board_id)
                        .order_by(TaskColumn.order_index, TaskColumn.id)
                    )
                ).scalars().all()
            )
            return columns

        # 4. Несколько — оставляем первую, с остальных снимаем флаг
        if len(defaults) > 1:
            keep_id = defaults[0].id
            extra_ids = [c.id for c in defaults[1:]]
            await self.db.execute(
                update(TaskColumn)
                .where(TaskColumn.id.in_(extra_ids))
                .values(is_default=False)
            )
            await self.db.commit()
            # Обновляем локальные объекты, чтобы ответ был консистентным
            for c in columns:
                if c.id == keep_id:
                    c.is_default = True
                elif c.id in extra_ids:
                    c.is_default = False

        return columns
    