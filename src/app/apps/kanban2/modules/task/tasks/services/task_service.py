# src/app/apps/kanban2/modules/task/task/services/task_service.py
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models.Task import Task
from ...task_boards.models.TaskBoard import TaskBoard
from ...task_column.models.TaskColumn import TaskColumn
from ..schemas.task import (
    TaskCreate,
    TaskUpdate,
    TaskReorderRequest,
    TaskMoveRequest,
    TaskResponse,
    TaskListFilter,
)

from src.core.utils.normalise_employee_id import normalise_employee_id


class TaskService:
    """
    Сервис задач.

    На вход идёт project_id:
      * по нему находим доску (board_id);
      * column_id опционален: задача может быть на доске проекта без статуса.

    Все методы возвращают TaskResponse (готовые схемы), а не ORM-объекты.
    project_id в ответе заполняется вручную в _to_response: он живёт на доске,
    а не на задаче, поэтому не читается через from_attributes.

    ВАЖНО: каждый публичный метод выполняет commit() внутри себя —
    метод является атомарной транзакцией. Если нужна составная операция,
    вызывающий код должен работать с сессией напрямую или использовать
    отдельный unit-of-work.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    # ------------------------------------------------------------------ #
    #                       Вспомогательные методы                       #
    # ------------------------------------------------------------------ #
    async def _get_board_by_project(
        self, project_id: int, create_if_missing: bool = False
    ) -> TaskBoard:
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

    async def _get_or_404(self, task_id: int) -> Task:
        """
        Задача + подгрузка board (нужна для get_by_id и проверки принадлежности).
        """
        stmt = (
            select(Task)
            .where(Task.id == task_id)
            .options(selectinload(Task.board))
        )
        task = (await self.session.execute(stmt)).scalar_one_or_none()
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Задача с id={task_id} не найдена",
            )
        return task

    async def _get_or_404_in_project(self, task_id: int, project_id: int) -> Task:
        """
        Задача + проверка, что она принадлежит доске проекта.
        Используется в методах, где project_id известен (update/move/delete/get).
        """
        task = await self._get_or_404(task_id)
        board = await self._get_board_by_project(project_id, create_if_missing=False)
        if task.board_id != board.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Задача id={task_id} не принадлежит project_id={project_id}",
            )
        return task

    async def _get_column_or_404(self, column_id: int) -> TaskColumn:
        column = await self.session.get(TaskColumn, column_id)
        if column is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Статус с id={column_id} не найден",
            )
        return column

    async def _get_column_in_project_or_404(
        self, column_id: int, project_id: int
    ) -> TaskColumn:
        """Колонка + проверка, что она принадлежит доске проекта."""
        board = await self._get_board_by_project(project_id, create_if_missing=False)
        column = await self._get_column_or_404(column_id)
        if column.board_id != board.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Статус id={column_id} не принадлежит project_id={project_id}",
            )
        return column

    async def _next_order_index(self, board_id: int, column_id: Optional[int]) -> int:
        """order_index в пределах board_id + column_id (NULL — отдельная очередь)."""
        stmt = select(func.coalesce(func.max(Task.order_index), -1)).where(
            Task.board_id == board_id,
            Task.is_active.is_(True),
        )
        if column_id is None:
            stmt = stmt.where(Task.column_id.is_(None))
        else:
            stmt = stmt.where(Task.column_id == column_id)

        max_idx = (await self.session.execute(stmt)).scalar()
        return (max_idx or -1) + 1

    async def _count_in_area(self, board_id: int, column_id: Optional[int]) -> int:
        """Количество активных задач в области (board_id, column_id)."""
        count_stmt = select(func.count(Task.id)).where(
            Task.board_id == board_id,
            Task.is_active.is_(True),
        )
        if column_id is None:
            count_stmt = count_stmt.where(Task.column_id.is_(None))
        else:
            count_stmt = count_stmt.where(Task.column_id == column_id)
        return (await self.session.execute(count_stmt)).scalar() or 0

    async def _shift_from(
        self,
        board_id: int,
        column_id: Optional[int],
        position: int,
        exclude_task_id: Optional[int] = None,
    ) -> None:
        """
        Сдвигает активные задачи области с order_index >= position на +1.
        Сортировка desc — чтобы не словить коллизии при UNIQUE(board_id, column_id, order_index).
        Не коммитит; вызывающий должен сделать flush() перед INSERT/UPDATE.
        """
        stmt = (
            select(Task)
            .where(
                Task.board_id == board_id,
                Task.is_active.is_(True),
                Task.order_index >= position,
            )
            .order_by(Task.order_index.desc())
        )
        if column_id is None:
            stmt = stmt.where(Task.column_id.is_(None))
        else:
            stmt = stmt.where(Task.column_id == column_id)
        if exclude_task_id is not None:
            stmt = stmt.where(Task.id != exclude_task_id)

        for t in (await self.session.execute(stmt)).scalars().all():
            t.order_index += 1
            t.touch()

    async def _shift_range_down(
        self,
        board_id: int,
        column_id: Optional[int],
        low: int,
        high: int,
    ) -> None:
        """
        Сдвигает активные задачи области с order_index в [low, high] на -1.
        Используется при перемещении задачи ВНИЗ внутри той же колонки.
        Сортировка asc — чтобы не словить коллизии при UNIQUE-индексе.
        Не коммитит.
        """
        stmt = (
            select(Task)
            .where(
                Task.board_id == board_id,
                Task.is_active.is_(True),
                Task.order_index >= low,
                Task.order_index <= high,
            )
            .order_by(Task.order_index.asc())
        )
        if column_id is None:
            stmt = stmt.where(Task.column_id.is_(None))
        else:
            stmt = stmt.where(Task.column_id == column_id)

        for t in (await self.session.execute(stmt)).scalars().all():
            t.order_index -= 1
            t.touch()

    async def _insert_with_shift(
        self,
        board_id: int,
        column_id: Optional[int],
        payload: TaskCreate,
        position: int,
    ) -> Task:
        """
        Общая логика вставки задачи на позицию со сдвигом существующих.
        Возвращает созданную ORM-задачу (без commit).
        """
        total = await self._count_in_area(board_id, column_id)
        position = max(0, min(position, total))

        await self._shift_from(board_id, column_id, position)
        await self.session.flush()

        task = Task(
            board_id=board_id,
            column_id=column_id,
            title=payload.title,
            description=payload.description,
            order_index=position,
            priority=payload.priority,
            is_active=payload.is_active,
            start_at=payload.start_at,
            due_at=payload.due_at,
        )
        self.session.add(task)
        await self.session.flush()
        return task

    def _to_response(self, task: Task, project_id: int) -> TaskResponse:
        """
        Ручная сборка TaskResponse: project_id берём из доски проекта,
        остальные поля — напрямую из ORM-объекта.
        """
        return TaskResponse(
            id=task.id,
            project_id=project_id,
            board_id=task.board_id,
            column_id=task.column_id,
            title=task.title,
            description=task.description,
            order_index=task.order_index,
            priority=task.priority,
            is_active=task.is_active,
            start_at=task.start_at,
            due_at=task.due_at,
            created_at=task.created_at,
            updated_at=task.updated_at,
            remove_at=task.remove_at,
        )

    # ------------------------------------------------------------------ #
    #                         LIST: по проекту                           #
    # ------------------------------------------------------------------ #
    async def list_by_project(
        self,
        project_id: int,
        filters: Optional[TaskListFilter] = None,
    ) -> list[TaskResponse]:
        """
        Все задачи доски проекта с фильтрацией.

        Фильтры:
        * only_active  — только активные (is_active=True);
        * employee_id  — задачи, назначенные сотруднику (TaskUser.employee_id);
        * is_final     — задачи в колонках с TaskColumn.is_final == is_final.
                        Задачи без колонки (column_id IS NULL) считаются
                        is_final=False.

        Подгрузка: board -> tasks -> assigned_users, column (selectinload),
        чтобы избежать N+1 при сборке ответа.
        """
        filters = filters or TaskListFilter()

        stmt = (
            select(TaskBoard)
            .where(TaskBoard.project_id == project_id)
            .options(
                selectinload(TaskBoard.tasks).options(
                    selectinload(Task.assigned_users),
                    selectinload(Task.column),
                )
            )
        )
        board = (await self.session.execute(stmt)).scalar_one_or_none()
        if board is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Доска для project_id={project_id} не найдена",
            )

        tasks = board.tasks

        # --- only_active ---
        if filters.only_active:
            tasks = [t for t in tasks if t.is_active]

        # --- employee_id ---
        if filters.employee_id is not None:
            employee_id = normalise_employee_id(filters.employee_id)  # str
            tasks = [
                t for t in tasks
                if any(
                    u.employee_id == employee_id and u.is_active
                    for u in t.assigned_users
                )
            ]

        # --- is_final ---
        if filters.is_final is not None:
            tasks = [
                t for t in tasks
                if bool(t.column and t.column.is_final) is filters.is_final
            ]

        # Сортировка: NULL-группа (без статуса) — в конце,
        # затем по колонке, order_index, id.
        tasks.sort(
            key=lambda t: (
                t.column_id is None,
                t.column_id or 0,
                t.order_index,
                t.id,
            )
        )

        return [self._to_response(t, project_id) for t in tasks]

    async def normalize_order(
        self, project_id: int, column_id: Optional[int] = None
    ) -> list[TaskResponse]:
        board = await self._get_board_by_project(project_id, create_if_missing=False)
        if column_id is not None:
            await self._get_column_in_project_or_404(column_id, project_id)

        await self._normalize_column_order(board.id, column_id)
        await self.session.commit()

        # вернуть актуальный порядок
        stmt = (
            select(Task)
            .where(Task.board_id == board.id, Task.is_active.is_(True))
            .order_by(Task.order_index, Task.id)
        )
        if column_id is None:
            stmt = stmt.where(Task.column_id.is_(None))
        else:
            stmt = stmt.where(Task.column_id == column_id)
        tasks = (await self.session.execute(stmt)).scalars().all()
        return [self._to_response(t, project_id) for t in tasks]

    async def _normalize_column_order(
        self,
        board_id: int,
        column_id: Optional[int],
    ) -> None:
        """
        Перенумеровывает активные задачи области (board_id, column_id) в 0..N-1
        по (order_index, id). Не коммитит — коммит делает вызывающий метод.
        Используется после create/delete/move, чтобы не было дыр и дублей.
        """
        stmt = (
            select(Task)
            .where(
                Task.board_id == board_id,
                Task.is_active.is_(True),
            )
            .order_by(Task.order_index, Task.id)
        )
        if column_id is None:
            stmt = stmt.where(Task.column_id.is_(None))
        else:
            stmt = stmt.where(Task.column_id == column_id)

        tasks = list((await self.session.execute(stmt)).scalars().all())
        for new_idx, t in enumerate(tasks):
            if t.order_index != new_idx:
                t.order_index = new_idx
                t.touch()

    async def insert_at(
        self,
        payload: TaskCreate,
        project_id: int,
        position: int,
    ) -> TaskResponse:
        """
        Вставляет задачу на позицию `position` (0-based) в колонке/области.
        Существующие задачи с order_index >= position сдвигаются на +1.
        position больше длины области → задача уходит в конец.
        """
        board = await self._get_board_by_project(project_id, create_if_missing=False)

        if payload.column_id is not None:
            column = await self._get_column_in_project_or_404(
                payload.column_id, project_id
            )
            board_id = column.board_id
            column_id = column.id
        else:
            board_id = board.id
            column_id = None

        if position < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="position должен быть >= 0",
            )

        task = await self._insert_with_shift(board_id, column_id, payload, position)
        await self.session.commit()
        await self.session.refresh(task)
        return self._to_response(task, project_id)

    # ------------------------------------------------------------------ #
    #                         LIST: по статусу                           #
    # ------------------------------------------------------------------ #
    async def list_by_column(
        self,
        column_id: Optional[int],
        project_id: int,
        only_active: bool = True,
    ) -> list[TaskResponse]:
        """
        Задачи одной колонки (статуса) в рамках проекта.
        column_id=None → задачи без статуса (column_id IS NULL).
        """
        board = await self._get_board_by_project(project_id, create_if_missing=False)

        stmt = select(Task)
        if column_id is not None:
            column = await self._get_column_in_project_or_404(column_id, project_id)
            stmt = stmt.where(
                Task.board_id == board.id,
                Task.column_id == column.id,
            )
        else:
            stmt = stmt.where(
                Task.board_id == board.id,
                Task.column_id.is_(None),
            )

        if only_active:
            stmt = stmt.where(Task.is_active.is_(True))
        stmt = stmt.order_by(Task.order_index, Task.id)

        tasks = (await self.session.execute(stmt)).scalars().all()
        return [self._to_response(t, project_id) for t in tasks]

    # ------------------------------------------------------------------ #
    #                                GET                                 #
    # ------------------------------------------------------------------ #
    async def get_by_id(self, task_id: int, project_id: int) -> TaskResponse:
        """
        Задача по id с проверкой принадлежности проекту.
        project_id обязателен — закрывает дыру изоляции.
        """
        task = await self._get_or_404_in_project(task_id, project_id)
        return self._to_response(task, project_id)

    # ------------------------------------------------------------------ #
    #                              CREATE                                #
    # ------------------------------------------------------------------ #
    async def create(self, payload: TaskCreate, project_id: int) -> TaskResponse:
        """
        Создаёт задачу.
        Контракт по order_index:
          * None  → задача уходит в конец области;
          * число → вставка на позицию со сдвигом существующих
                    (как в insert_at; значение clamp'ится к длине области).
        """
        board = await self._get_board_by_project(project_id, create_if_missing=False)

        if payload.column_id is not None:
            column = await self._get_column_in_project_or_404(payload.column_id, project_id)
            board_id = column.board_id
            column_id = column.id
        else:
            board_id = board.id
            from ...task_column.services.task_column_service import TaskColumnService
            taskColumnService = TaskColumnService(self.session)
            column = await taskColumnService._get_default_column_or_404(board_id)
            column_id = column.board_id
            

        explicit_order = getattr(payload, "order_index", None)

        if explicit_order is None:
            # В конец области — без сдвига.
            order_index = await self._next_order_index(board_id, column_id)
            task = Task(
                board_id=board_id,
                column_id=column_id,
                title=payload.title,
                description=payload.description,
                order_index=order_index,
                priority=payload.priority,
                is_active=payload.is_active,
                start_at=payload.start_at,
                due_at=payload.due_at,
            )
            self.session.add(task)
            await self.session.flush()
        else:
            # Явная позиция — вставка со сдвигом.
            task = await self._insert_with_shift(
                board_id, column_id, payload, explicit_order
            )

        await self._normalize_column_order(board_id, column_id)
        await self.session.commit()
        await self.session.refresh(task)
        return self._to_response(task, project_id)

    # ------------------------------------------------------------------ #
    #                              UPDATE                                #
    # ------------------------------------------------------------------ #
    async def update(
        self,
        task_id: int,
        payload: TaskUpdate,
        project_id: int,
    ) -> TaskResponse:
        task = await self._get_or_404_in_project(task_id, project_id)
        data = payload.model_dump(exclude_unset=True)

        column_changed = (
            "column_id" in data and data["column_id"] != task.column_id
        )

        src_board_id = task.board_id
        src_column_id = task.column_id

        if column_changed:
            new_column_id = data["column_id"]
            if new_column_id is None:
                # Снятие статуса: задача остаётся на доске проекта.
                dst_board_id = task.board_id
                dst_column_id = None
            else:
                new_column = await self._get_column_in_project_or_404(
                    new_column_id, project_id
                )
                dst_board_id = new_column.board_id
                dst_column_id = new_column.id

            # При смене колонки order_index пересчитываем в конец целевой области,
            # чтобы не было дублей; после setattr нормализуем обе области.
            data["order_index"] = await self._next_order_index(
                dst_board_id, dst_column_id
            )

        for field, value in data.items():
            setattr(task, field, value)

        task.touch()
        await self.session.flush()

        if column_changed:
            if (src_board_id, src_column_id) != (task.board_id, task.column_id):
                await self._normalize_column_order(src_board_id, src_column_id)
            await self._normalize_column_order(task.board_id, task.column_id)

        await self.session.commit()
        await self.session.refresh(task)
        return self._to_response(task, project_id)

    # ------------------------------------------------------------------ #
    #                              DELETE                                #
    # ------------------------------------------------------------------ #
    async def delete(
        self, task_id: int, project_id: int, hard: bool = False
    ) -> None:
        """
        Удаляет задачу (мягко или жёстко).
        project_id обязателен — закрывает дыру изоляции.
        """
        task = await self._get_or_404_in_project(task_id, project_id)
        board_id = task.board_id
        column_id = task.column_id

        if hard:
            await self.session.delete(task)
            await self.session.flush()
        else:
            task.is_active = False
            task.touch()

        await self._normalize_column_order(board_id, column_id)
        await self.session.commit()

    # ------------------------------------------------------------------ #
    #                              MOVE                                  #
    # ------------------------------------------------------------------ #
    async def move(
        self,
        task_id: int,
        payload: TaskMoveRequest,
        project_id: int,
    ) -> TaskResponse:
        task = await self._get_or_404_in_project(task_id, project_id)

        src_board_id = task.board_id
        src_column_id = task.column_id
        old_order_index = task.order_index

        # 1. Определяем целевую область
        if payload.column_id is not None:
            target_column = await self._get_column_in_project_or_404(
                payload.column_id, project_id
            )
            dst_board_id = target_column.board_id
            dst_column_id = target_column.id
        else:
            dst_board_id = task.board_id
            dst_column_id = None

            from ...task_column.services.task_column_service import TaskColumnService
            taskColumnService = TaskColumnService(self.session)
            column = await taskColumnService._get_default_column_or_404(dst_board_id)    
            dst_column_id = column.id
            
        position = max(payload.order_index, 0)

        same_area = (
            (src_board_id, src_column_id) == (dst_board_id, dst_column_id)
        )

        if same_area and position > old_order_index:
            # Перемещение ВНИЗ внутри той же колонки:
            # сдвигаем диапазон (old_order_index, position] на -1.
            await self._shift_range_down(
                dst_board_id,
                dst_column_id,
                low=old_order_index + 1,
                high=position,
            )
            task.order_index = position
        else:
            # Перемещение вверх или в другую область:
            # сдвигаем всё >= position на +1 (кроме самой задачи).
            await self._shift_from(
                dst_board_id, dst_column_id, position, exclude_task_id=task.id
            )
            task.order_index = position

        # 2. Переносим задачу
        task.column_id = dst_column_id
        task.board_id = dst_board_id
        task.touch()

        await self.session.flush()

        # 3. Нормализуем обе области — на случай дыр/дублей
        if (src_board_id, src_column_id) != (dst_board_id, dst_column_id):
            await self._normalize_column_order(src_board_id, src_column_id)
        await self._normalize_column_order(dst_board_id, dst_column_id)

        await self.session.commit()
        await self.session.refresh(task)
        return self._to_response(task, project_id)

    # ------------------------------------------------------------------ #
    #                             REORDER                                #
    # ------------------------------------------------------------------ #
    async def reorder(
        self,
        payload: TaskReorderRequest,
        project_id: int,
        column_id: Optional[int] = None,
    ) -> list[TaskResponse]:
        """
        Массовое обновление order_index в рамках проекта.

        column_id=None означает «задачи без статуса» (column_id IS NULL).
        Область строго одна:
          * column_id задан → все задачи должны быть из этой колонки;
          * column_id=None  → все задачи должны быть без статуса
                              и принадлежать доске проекта.

        ВАЖНО: order_index из payload — это только подсказка порядка.
        После нормализации финальные значения всегда 0..N-1.
        """
        board = await self._get_board_by_project(project_id, create_if_missing=False)

        ids = [item.id for item in payload.items]
        if len(ids) != len(set(ids)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="В запросе есть дублирующиеся id задач",
            )

        stmt = select(Task).where(Task.id.in_(ids))
        tasks = {t.id: t for t in (await self.session.execute(stmt)).scalars().all()}

        missing = set(ids) - set(tasks.keys())
        if missing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Задачи не найдены: {sorted(missing)}",
            )

        for t in tasks.values():
            if t.board_id != board.id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Задача id={t.id} не принадлежит project_id={project_id}",
                )
            if t.column_id != column_id:   # None == None → True
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Задача id={t.id} не принадлежит колонке "
                        f"{'None (без статуса)' if column_id is None else f'id={column_id}'}"
                    ),
                )

        for item in payload.items:
            tasks[item.id].order_index = item.order_index
            tasks[item.id].touch()

        await self.session.flush()
        await self._normalize_column_order(board.id, column_id)
        await self.session.commit()

        # Один select после commit вместо N+1 refresh.
        fresh_stmt = select(Task).where(Task.id.in_(ids))
        fresh = {
            t.id: t for t in (await self.session.execute(fresh_stmt)).scalars().all()
        }
        return [self._to_response(fresh[item.id], project_id) for item in payload.items]