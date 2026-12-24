from datetime import datetime, timezone, date as DateType
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from ..models.Project import Project
from ..models.ProjectData import ProjectData
from ..schemas._project import ProjectCreate, ProjectUpdate, ProjectFullResponce
from ..exceptions.project import (
    ProjectNotFoundException,
    InvalidDateFormatException,
    ProjectBoardCreationFailedException,
    ProjectPersistenceException,
    ProjectAttachmentsLoadException,
    ProjectUsersLoadException,
)


class ProjectService:
    """Сервис для работы с проектами."""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    async def get_project_by_id(self, project_id: int) -> Optional[Project]:
        query = (
            select(Project)
            .options(selectinload(Project.data), selectinload(Project.card))
            .where(Project.id == project_id)
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def get_project_by_id_big(self, project_id: int) -> Optional[Project]:
        """"""
        from ....task.task_boards.models.TaskBoard import TaskBoard
        query = (
            select(Project)
            .options(
                # Коллекции -> selectinload (не раздувают строки, безопасны для async)
                joinedload(Project.card),
                selectinload(Project.attachments),
                # Одиночные связи (1:1) -> joinedload (один JOIN, без лишнего запроса)
                joinedload(Project.data),
                joinedload(Project.task_board),
            )
            .where(Project.id == project_id)
        )
        result = await self.db.execute(query)
        temp = result.unique().scalar_one_or_none()
        return temp
    
    async def get_projects(
        self, page: int = 1, page_size: int = 10, is_active: Optional[bool] = None
    ) -> tuple[list[Project], int]:
        query = select(Project).options(selectinload(Project.data))
        if is_active is not None:
            query = query.where(Project.is_active == is_active)

        count_query = select(func.count()).select_from(Project)
        if is_active is not None:
            count_query = count_query.where(Project.is_active == is_active)

        total = (await self.db.execute(count_query)).scalar()
        
        offset = (page - 1) * page_size
        query = query.offset(offset).limit(page_size).order_by(Project.create_at.desc())

        projects = (await self.db.execute(query)).scalars().all()
        return list(projects), total

    async def create_project(self, project_data: ProjectCreate) -> Project:
        project = Project(name=project_data.name, is_active=True)
        self.db.add(project)
        await self.db.flush()  # получаем ID для связанных данных

        if project_data.data:
            start_date_obj = self._parse_date(project_data.data.start_date, "start_date")
            end_date_obj = self._parse_date(project_data.data.end_date, "end_date")

            finances_dict = (
                project_data.data.finances.model_dump()
                if project_data.data.finances else None
            )

            new_data = ProjectData(
                project_id=project.id,
                big_description=project_data.data.big_description,
                start_date=start_date_obj,
                end_date=end_date_obj,
                initiator_id=project_data.data.initiator_id,
                manager_id=project_data.data.manager_id,
                finances=finances_dict,
            )
            self.db.add(new_data)

        try:
            await self.db.commit()
            await self.db.refresh(project, ["data"])
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(
                f"Ошибка сохранения проекта: {e}"
            ) from e

        # Создание доски — после коммита проекта
        from ....task.task_boards.services.task_board_service import (
            TaskBoardService, TaskBoardCreate,
        )
        task_board_service = TaskBoardService(db_session=self.db)
        try:
            await task_board_service.create_board(
                TaskBoardCreate(name=project.name, description="", project_id=project.id)
            )
        except Exception as e:
            raise ProjectBoardCreationFailedException(
                f"Не удалось создать доску для проекта id={project.id}: {e}"
            ) from e

        return project

    async def update_project(
        self, project_id: int, project_data: ProjectUpdate
    ) -> Project:
        project = await self.get_project_by_id(project_id)
        if not project:
            raise ProjectNotFoundException(f"Проект id={project_id} не найден")

        if project_data.name is not None:
            project.name = project_data.name
        if project_data.is_active is not None:
            project.is_active = project_data.is_active

        if project_data.data:
            if project.data:
                if project_data.data.big_description is not None:
                    project.data.big_description = project_data.data.big_description

                if project_data.data.start_date is not None:
                    project.data.start_date = self._parse_date(
                        project_data.data.start_date, "start_date"
                    )

                if project_data.data.end_date is not None:
                    project.data.end_date = self._parse_date(
                        project_data.data.end_date, "end_date"
                    )

                if project_data.data.initiator_id is not None:
                    project.data.initiator_id = project_data.data.initiator_id

                if project_data.data.manager_id is not None:
                    project.data.manager_id = project_data.data.manager_id

                if project_data.data.finances is not None:
                    project.data.finances = project_data.data.finances.model_dump()
            else:
                start_date_obj = self._parse_date(
                    project_data.data.start_date, "start_date"
                )
                end_date_obj = self._parse_date(
                    project_data.data.end_date, "end_date"
                )

                finances_dict = (
                    project_data.data.finances.model_dump()
                    if project_data.data.finances else None
                )

                new_data = ProjectData(
                    project_id=project.id,
                    big_description=project_data.data.big_description,
                    start_date=start_date_obj,
                    end_date=end_date_obj,
                    initiator_id=project_data.data.initiator_id,
                    manager_id=project_data.data.manager_id,
                    finances=finances_dict,
                )
                self.db.add(new_data)

        project.touch()

        try:
            await self.db.commit()
            await self.db.refresh(project, ["data"])
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(
                f"Ошибка обновления проекта id={project_id}: {e}"
            ) from e

        return project

    async def delete_project(self, project_id: int) -> bool:
        project = await self.get_project_by_id(project_id)
        if not project:
            raise ProjectNotFoundException(f"Проект id={project_id} не найден")

        project.is_active = False
        project.remove_at = datetime.now(timezone.utc)
        project.touch()

        try:
            await self.db.commit()
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(
                f"Ошибка мягкого удаления проекта id={project_id}: {e}"
            ) from e

        return True

    async def hard_delete_project(self, project_id: int) -> bool:
        project = await self.get_project_by_id(project_id)
        if not project:
            raise ProjectNotFoundException(f"Проект id={project_id} не найден")

        await self.db.delete(project)

        try:
            await self.db.commit()
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(
                f"Ошибка жёсткого удаления проекта id={project_id}: {e}"
            ) from e

        return True

    async def get_full_project_info(self, project_id: int) -> ProjectFullResponce:
        project_info = await self.get_project_by_id(project_id)
        if not project_info:
            raise ProjectNotFoundException(f"Проект id={project_id} не найден")

        from ...attachment.services.project_attachment_service import AttachmentService
        try:
            attachments = await AttachmentService.get_attachments_by_project(
                self.db, project_id
            )
        except Exception as e:
            raise ProjectAttachmentsLoadException(
                f"Не удалось загрузить вложения проекта id={project_id}: {e}"
            ) from e

        from ....task.task_boards.services.task_board_user_service import (
            TaskBoardUserService,
        )
        try:
            project_users = await TaskBoardUserService.get_by_project(self.db, project_id)
        except Exception as e:
            raise ProjectUsersLoadException(
                f"Не удалось загрузить пользователей проекта id={project_id}: {e}"
            ) from e

        return ProjectFullResponce(
            project=project_info, attachments=attachments, users=project_users
        )

    # ---------- helper ----------

    @staticmethod
    def _parse_date(value: Optional[str], field: str) -> Optional[DateType]:
        """Парсит ISO-дату или бросает InvalidDateFormatException."""
        if not value:
            return None
        try:
            return DateType.fromisoformat(value)
        except (ValueError, TypeError) as e:
            raise InvalidDateFormatException(
                f"Некорректный формат даты в поле '{field}': {value!r}. "
                f"Ожидается YYYY-MM-DD."
            ) from e
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
            
    
    