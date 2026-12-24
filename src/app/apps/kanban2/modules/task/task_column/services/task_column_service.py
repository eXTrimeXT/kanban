from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select, func, and_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...tasks.models.Task import Task
from datetime import datetime, timezone

from ..models.TaskColumn import TaskColumn
from ...task_boards.models.TaskBoard import TaskBoard
from ..schemas.task_column import (
    TaskColumnCreate,
    TaskColumnUpdate,
    TaskColumnReorderRequest,
    TaskColumnResponse,
)


class TaskColumnService:
    """
    Сервис для работы со статусами (колонками) канбан-доски.

    Логика:
      * project_id=None  -> глобальный статус (board_id=None)
      * project_id указан -> находим/создаём доску проекта и привязываем колонку к ней
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    # ------------------------------------------------------------------ #
    #                          Вспомогательные методы                    #
    # ------------------------------------------------------------------ #
    async def _get_board_by_project(
        self, project_id: int, create_if_missing: bool = True
    ) -> TaskBoard:
        """Доска проекта; при create_if_missing=True — создаётся, иначе 404."""
        stmt = select(TaskBoard).where(TaskBoard.project_id == project_id)
        board = (await self.session.execute(stmt)).scalar_one_or_none()

        if board is None:
            if not create_if_missing:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Доска для project_id={project_id} не найдена",
                )
            board = TaskBoard(project_id=project_id)
            self.session.add(board)
            await self.session.flush()
        return board
    
    async def _reset_default_flag(
        self,
        board_id: int,
        exclude_id: Optional[int] = None,
    ) -> None:
        """
        Снимает флаг is_default со всех колонок доски,
        кроме exclude_id (если передан).
        Не коммитит — коммит делает вызывающий метод.
        """
        stmt = (
            update(TaskColumn)
            .where(TaskColumn.board_id == board_id)
            .where(TaskColumn.is_default.is_(True))
        )
        if exclude_id is not None:
            stmt = stmt.where(TaskColumn.id != exclude_id)

        await self.session.execute(stmt.values(is_default=False))
        
    async def _get_or_404(self, column_id: int) -> TaskColumn:
        stmt = (
            select(TaskColumn)
            .where(TaskColumn.id == column_id)
            .options(selectinload(TaskColumn.board))   # ← чтобы project_id был доступен
        )
        column = (await self.session.execute(stmt)).scalar_one_or_none()
        if column is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Статус с id={column_id} не найден",
            )
        return column

    async def _normalise_orders(self, board_id: int, only_activ = True) -> None:
        """
        Переиндексирует все колонки доски в 0..N-1 по текущему порядку
        (order_index, id). Не коммитит — коммит у вызывающего.
        """
        if only_activ:
            stmt = (
                select(TaskColumn.id)
                .where(TaskColumn.board_id == board_id, TaskColumn.is_active.is_(True),)
                .order_by(TaskColumn.order_index, TaskColumn.id)
            )
        else:
            stmt = (
                select(TaskColumn.id)
                .where(TaskColumn.board_id == board_id, )
                .order_by(TaskColumn.order_index, TaskColumn.id)
            )
        ids = (await self.session.execute(stmt)).scalars().all()

        for new_index, col_id in enumerate(ids):
            await self.session.execute(
                update(TaskColumn)
                .where(TaskColumn.id == col_id)
                .values(order_index=new_index)
            )
        await self.session.flush()


    async def _insert( self, board_id: int, column_id: int, target_index: int, only_activ = True,
    ) -> None:
        """
        Ставит колонку column_id на позицию target_index,
        сдвигая остальные колонки доски.

        Предполагается, что перед вызовом порядок нормализован
        (0..N-1), но метод устойчив и без этого — сначала нормализует сам.
        Не коммитит — коммит у вызывающего.
        """
        # 1) Приводим порядок к 0..N-1, чтобы target_index был предсказуем
        await self._normalise_orders(board_id)

        # 2) Достаём текущую позицию колонки
        if only_activ:
            stmt = select(TaskColumn.order_index).where(
                TaskColumn.id == column_id,
                TaskColumn.board_id == board_id,
                TaskColumn.is_active.is_(True),
            )
        else:
            stmt = select(TaskColumn.order_index).where(
                TaskColumn.id == column_id,
                TaskColumn.board_id == board_id,
            )
        current_index = (await self.session.execute(stmt)).scalar_one_or_none()

        if current_index is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Статус id={column_id} не найден на доске id={board_id}",
            )

        # 3) Ограничиваем target_index разумными пределами [0, N-1]
        count_stmt = select(func.count(TaskColumn.id)).where(
            TaskColumn.board_id == board_id
        )
        total = (await self.session.execute(count_stmt)).scalar_one()
        target_index = max(0, min(target_index, total - 1))

        if target_index == current_index:
            return

        # 4) Сдвигаем «задетые» колонки
        if target_index < current_index:
            # двигаем вверх: всё, что в [target_index, current_index-1], +1
            await self.session.execute(
                update(TaskColumn)
                .where(
                    TaskColumn.board_id == board_id,
                    TaskColumn.order_index >= target_index,
                    TaskColumn.order_index < current_index,
                    TaskColumn.id != column_id,
                )
                .values(order_index=TaskColumn.order_index + 1)
            )
        else:
            # двигаем вниз: всё, что в (current_index, target_index], -1
            await self.session.execute(
                update(TaskColumn)
                .where(
                    TaskColumn.board_id == board_id,
                    TaskColumn.order_index > current_index,
                    TaskColumn.order_index <= target_index,
                    TaskColumn.id != column_id,
                )
                .values(order_index=TaskColumn.order_index - 1)
            )
        await self.session.execute(
            update(TaskColumn)
            .where(TaskColumn.id == column_id)
            .values(order_index=target_index)
        )
        
        
    async def _archive_tasks_in_column(self, column_id: int) -> int:
        """
        Помечает все активные задачи колонки архивными (is_active=False).
        Возвращает количество заархивированных задач.
        Не коммитит.
        """
        now = datetime.now(timezone.utc)
        stmt = (
            update(Task)
            .where(
                Task.column_id == column_id,
                Task.is_active.is_(True),
            )
            .values(is_active=False, updated_at=now)
        )
        result = await self.session.execute(stmt)
        return result.rowcount or 0

    async def _get_default_column_or_404(self, board_id: int) -> TaskColumn:
        """
        Колонка по умолчанию (is_default=True) на доске.
        Если её нет — 400: переносить задачи некуда.
        """
        stmt = select(TaskColumn).where(
            TaskColumn.board_id == board_id,
            TaskColumn.is_default.is_(True),
        )
        column = (await self.session.execute(stmt)).scalar_one_or_none()
        if column is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"На доске id={board_id} нет колонки по умолчанию "
                    f"(is_default=True) — перенос задач невозможен"
                ),
            )
        return column

    async def _move_tasks_to_column(
        self, src_column_id: int, dst_column_id: int
    ) -> int:
        """
        Переносит все задачи из src_column_id в dst_column_id.
        order_index пересчитывается: задачи встают в конец целевой колонки
        в порядке (order_index, id) исходной.

        Возвращает количество перенесённых задач.
        Не коммитит.
        """
        dst_column = await self.session.get(TaskColumn, dst_column_id)
        if dst_column is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Целевая колонка id={dst_column_id} не найдена",
            )

        # 1. Максимальный order_index в целевой колонке (среди активных)
        max_stmt = select(func.coalesce(func.max(Task.order_index), -1)).where(
            Task.board_id == dst_column.board_id,
            Task.column_id == dst_column_id,
            Task.is_active.is_(True),
        )
        start_index = ((await self.session.execute(max_stmt)).scalar() or -1) + 1

        # 2. Достаём задачи исходной колонки в порядке следования
        src_stmt = (
            select(Task)
            .where(Task.column_id == src_column_id)
            .order_by(Task.order_index, Task.id)
        )
        tasks = list((await self.session.execute(src_stmt)).scalars().all())
        if not tasks:
            return 0

        now = datetime.now(timezone.utc)

        # 3. Переносим: меняем column_id и переназначаем order_index
        #    последовательно, чтобы не было дублей в целевой колонке.
        for offset, t in enumerate(tasks):
            t.column_id = dst_column_id
            t.order_index = start_index + offset
            t.updated_at = now

        await self.session.flush()
        return len(tasks)

    # ------------------------------------------------------------------ #
    #                              LIST                                  #
    # ------------------------------------------------------------------ #
    async def list_columns(
        self, project_id: int, only_active: bool = False
    ) -> list[TaskColumnResponse]:
        board = await self._get_board_by_project(project_id, create_if_missing=False)

        stmt = (
            select(TaskColumn)
            .where(TaskColumn.board_id == board.id)
            .options(selectinload(TaskColumn.board))
            .order_by(TaskColumn.order_index, TaskColumn.id)
        )
        if only_active:
            stmt = stmt.where(TaskColumn.is_active.is_(True))

        columns = (await self.session.execute(stmt)).scalars().all()
        return [TaskColumnResponse.model_validate(c) for c in columns]

    # ------------------------------------------------------------------ #
    #                               GET                                  #
    # ------------------------------------------------------------------ #
    async def get_by_id(self, column_id: int) -> TaskColumnResponse:
        column = await self._get_or_404(column_id)
        return TaskColumnResponse.model_validate(column)

    # ------------------------------------------------------------------ #
    #                              CREATE                                #
    # ------------------------------------------------------------------ #
    async def create(
        self, payload: TaskColumnCreate, project_id: int
    ) -> TaskColumnResponse:
        board = await self._get_board_by_project(project_id, create_if_missing=True)
        board_id = board.id

        order_index = payload.order_index
        if order_index == 0:
            stmt = select(func.coalesce(func.max(TaskColumn.order_index), -1)).where(
                TaskColumn.board_id == board_id
            )
            max_idx = (await self.session.execute(stmt)).scalar()
            order_index = (max_idx or -1) + 1

        if payload.is_default:
            await self._reset_default_flag(board_id)

        column = TaskColumn(
            board_id=board_id,
            name=payload.name,
            description=payload.description,
            order_index=order_index,
            color=payload.color,
            is_default=payload.is_default,
            is_final=payload.is_final,
            is_active=payload.is_active,
        )
        self.session.add(column)
        await self.session.commit()

        # «Оживляем» объект + подгружаем board для project_id
        await self.session.refresh(column)
        await self.session.refresh(column, attribute_names=["board"])
        return TaskColumnResponse.model_validate(column)


    # ------------------------------------------------------------------ #
    #                              UPDATE                                #
    # ------------------------------------------------------------------ #
    async def update(
        self, column_id: int, payload: TaskColumnUpdate
    ) -> TaskColumnResponse:
        column = await self._get_or_404(column_id)
        data = payload.model_dump(exclude_unset=True)

        if data.get("is_default"):
            await self._reset_default_flag(column.board_id, exclude_id=column.id)

        for field, value in data.items():
            setattr(column, field, value)

        await self.session.commit()
        await self.session.refresh(column)
        await self.session.refresh(column, attribute_names=["board"])
        return TaskColumnResponse.model_validate(column)

    # ------------------------------------------------------------------ #
    #                              DELETE                                #
    # ------------------------------------------------------------------ #
    async def delete(self, column_id: int, hard: bool = False) -> None:
        column = await self._get_or_404(column_id)
        if column.is_default:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Нельзя удалить базовую (default) колонку",
            )

        board_id = column.board_id

        if hard:
            # Полное удаление: переносим задачи на колонку по умолчанию,
            # чтобы FK task.column_id (ondelete="RESTRICT") не блокировал DELETE
            # и задачи не потеряли статус.
            default_column = await self._get_default_column_or_404(board_id)
            await self._move_tasks_to_column(
                src_column_id=column_id,
                dst_column_id=default_column.id,
            )
            await self.session.delete(column)
        else:
            # Мягкое удаление: архивируем задачи, колонку помечаем is_active=False.
            await self._archive_tasks_in_column(column_id)
            column.is_active = False

        # Применяем изменения по колонке/задачам до нормализации.
        await self.session.flush()

        # Убираем «дырку» в нумерации колонок доски.
        await self._normalise_orders(board_id)
        await self.session.commit()

    # ------------------------------------------------------------------ #
    #                             REORDER                                #
    # ------------------------------------------------------------------ #
    from ..schemas.task_column import TaskColumnResponse   # добавить импорт

    async def reorder(
        self,
        payload: TaskColumnReorderRequest,
        project_id: int,
    ) -> list[TaskColumnResponse]:
        board = await self._get_board_by_project(project_id, create_if_missing=False)

        ids = [item.id for item in payload.items]

        if len(ids) != len(set(ids)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="В запросе есть дублирующиеся id статусов",
            )

        stmt = select(TaskColumn).where(TaskColumn.id.in_(ids))
        columns = {c.id: c for c in (await self.session.execute(stmt)).scalars().all()}

        missing = set(ids) - set(columns.keys())
        if missing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Статусы не найдены: {sorted(missing)}",
            )

        for col in columns.values():
            if col.board_id != board.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Статус id={col.id} не принадлежит доске project_id={project_id}",
                )

        for item in payload.items:
            columns[item.id].order_index = item.order_index

        await self.session.commit()

        # «Оживляем» объекты, пока сессия открыта (await → greenlet есть)
        for col in columns.values():
            await self.session.refresh(col)

        return [
            TaskColumnResponse.model_validate(columns[item.id])
            for item in payload.items
        ]


    async def move(
        self,
        project_id: int,
        column_id: int,
        new_order_index: int,
    ) -> TaskColumnResponse:
        board = await self._get_board_by_project(project_id, create_if_missing=False)

        # Проверяем, что колонка принадлежит этой доске
        column = await self._get_or_404(column_id)
        if column.board_id != board.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Статус id={column_id} не принадлежит доске project_id={project_id}",
            )

        await self._insert(board.id, column_id, new_order_index)

        # Опционально: полностью нормализовать после вставки
        # (insert уже даёт 0..N-1, но для подстраховки)
        await self._normalise_orders(board.id)

        await self.session.commit()

        await self.session.refresh(column)
        await self.session.refresh(column, attribute_names=["board"])
        return TaskColumnResponse.model_validate(column)
