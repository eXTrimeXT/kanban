from datetime import datetime, timezone
from typing import List, Optional, Dict, Any

from sqlalchemy import case, func, select, or_, text, cast, Numeric, lateral, true
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from ..models.Project import Project
from ..models.ProjectData import ProjectData
from ....task.task_boards.models.TaskBoard import TaskBoard
from ....task.task_boards.models.TaskBoardUser import TaskBoardUser
from ....task.tasks.models.Task import Task
from ....task.tasks.models.TaskUser import TaskUser

from fastapi import HTTPException
from ..schemas.project_schemas import (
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
    ProjectFullResponse,
    TaskBoardUserResponse,
    ProjectStatusCounts,
    ProjectFilter,
    ProjectFinancialSummary,
)

# Импортируем enum классы для использования в запросах
from ..models.Enums import ProjectStatus, ProjectPriority

from ....user.user_profile.schemas.UserProfile import UserProfileFullResponse, UserProfileListResponse

from ..exceptions.project import (
    ProjectNotFoundException,
    ProjectPersistenceException,
    ProjectUsersLoadException,
)

from src.core.utils.normalise_employee_id import normalise_employee_id
from ...attachment.services.project_attachment_service import AttachmentService
from fastapi import UploadFile

from ....user.user_profile.services.UserProfile_service import UserProfileService

class ProjectService:
    """Сервис для управления проектами"""
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
        self._user_profile_service = UserProfileService(db_session)
    
    
    async def _enrich_members(
        self,
        members: List[TaskBoardUser],
    ) -> List[ProjectMemberResponse]:
        if not members:
            return []

        employee_ids = [m.employee_id for m in members]
        full_profiles = await self._user_profile_service.get_profiles_by_ids(employee_ids)
        profile_map: Dict[str, UserProfileFullResponse] = {
            p.employee_id: p for p in full_profiles if p is not None
        }

        enriched: List[ProjectMemberResponse] = []
        for m in members:
            base = ProjectMemberResponse.model_validate(m)   # user_info = None
            full = profile_map.get(m.employee_id)
            if full is not None:
                base = base.model_copy(update={"user_info": full})
            enriched.append(base)

        return enriched
    
    async def _enrich_attachments(
        self,
        attachments: List[Any],
    ) -> List[AttachmentResponse]:
        """
        Обогащает вложения профилями пользователей, загрузивших файл.
        uploaded_by в модели хранится как employee_id (строка),
        а в схеме AttachmentResponse.uploaded_by — это UserProfileFullResponse.
        """
        if not attachments:
            return []

        employee_ids = [
            att.uploaded_by for att in attachments
            if getattr(att, "uploaded_by", None)
        ]

        profile_map: Dict[str, UserProfileFullResponse] = {}
        if employee_ids:
            full_profiles = await self._user_profile_service.get_profiles_by_ids(employee_ids)
            profile_map = {
                p.employee_id: p for p in full_profiles if p is not None
            }

        enriched: List[AttachmentResponse] = []
        for att in attachments:
            base = AttachmentResponse.model_validate(
                {**att.__dict__, "uploaded_by": None}
            )
            uploader = profile_map.get(att.uploaded_by) if att.uploaded_by else None
            if uploader is not None:
                base = base.model_copy(update={"uploaded_by": uploader})
            enriched.append(base)

        return enriched
    
    def _build_base_conditions(self, filters: ProjectFilter) -> list:
        """
        Базовые условия выборки проектов — единый источник правды
        для get_projects и get_total_financial_summary.
        """
        conditions = [Project.is_active == filters.is_active]

        if filters.search and filters.search.strip():
            pattern = f"%{filters.search.strip()}%"
            conditions.append(
                or_(
                    Project.name.ilike(pattern),
                    ProjectData.big_description.ilike(pattern),
                )
            )

        if filters.status:
            conditions.append(ProjectData.status == filters.status)
        if filters.priority:
            conditions.append(ProjectData.priority == filters.priority)
        if filters.manager_id:
            conditions.append(ProjectData.manager_id == filters.manager_id)
        if filters.initiator_id:
            conditions.append(ProjectData.initiator_id == filters.initiator_id)

        if filters.created_from:
            conditions.append(Project.create_at >= filters.created_from)
        if filters.created_to:
            conditions.append(Project.create_at <= filters.created_to)
        if filters.start_date_from:
            conditions.append(ProjectData.start_date >= filters.start_date_from)
        if filters.start_date_to:
            conditions.append(ProjectData.start_date <= filters.start_date_to)
        if filters.end_date_from:
            conditions.append(ProjectData.end_date >= filters.end_date_from)
        if filters.end_date_to:
            conditions.append(ProjectData.end_date <= filters.end_date_to)

        return conditions
    
    async def get_total_financial_summary(
        self,
        filters: Optional[ProjectFilter] = None,
    ) -> ProjectFinancialSummary:
        filters = filters or ProjectFilter()
        base_conditions = self._build_base_conditions(filters)

        exp = func.jsonb_array_elements(
            ProjectData.finances["expenses"]
        ).table_valued("value").alias("exp")

        rep = func.jsonb_array_elements(
            ProjectData.finances["replenishments"]
        ).table_valued("value").alias("rep")

        expenses_sq = (
            select(func.sum(cast(exp.c.value.op("->>")("amount"), Numeric)))
            .select_from(Project)
            .join(ProjectData, ProjectData.project_id == Project.id)
            .outerjoin(exp, true())  # LEFT JOIN LATERAL ... ON TRUE
            .where(*base_conditions)
            .scalar_subquery()
        )

        replenishments_sq = (
            select(func.sum(cast(rep.c.value.op("->>")("amount"), Numeric)))
            .select_from(Project)
            .join(ProjectData, ProjectData.project_id == Project.id)
            .outerjoin(rep, true())
            .where(*base_conditions)
            .scalar_subquery()
        )

        query = select(
            func.coalesce(expenses_sq, 0).label("total_expenses"),
            func.coalesce(replenishments_sq, 0).label("total_replenishments"),
        )

        row = (await self.db.execute(query)).one()

        total_expenses = float(row.total_expenses or 0)
        total_replenishments = float(row.total_replenishments or 0)

        return ProjectFinancialSummary(
            total_expenses=round(total_expenses, 2),
            total_replenishments=round(total_replenishments, 2),
            balance=round(total_replenishments - total_expenses, 2),
        )
    
    ALLOWED_ORDER_FIELDS = {
        "create_at": Project.create_at,
        "update_at": Project.update_at,
        "last_activity_at": Project.last_activity_at,
        "name": Project.name,
    }
    
    def _is_status_or_priority_condition(self, condition) -> bool:
        """
        Определяет, относится ли условие к статусу/приоритету.
        Такие условия исключаются из запроса счётчиков,
        чтобы пользователь видел полную картину по статусам.
        """
        try:
            return getattr(condition, "left", None) is ProjectData.status \
                or getattr(condition, "left", None) is ProjectData.priority
        except Exception:
            return False
        
    async def get_projects(self, skip=0, limit=100, filters=None) -> ProjectListResponse:
        filters = filters or ProjectFilter()
        base_conditions = self._build_base_conditions(filters)

        counts_conditions = [
            c for c in base_conditions
            if not self._is_status_or_priority_condition(c)
        ]

        counts_query = (
            select(
                func.count(Project.id).label("total"),
                func.sum(case((ProjectData.status == ProjectStatus.PLANNING, 1), else_=0)).label("planning"),
                func.sum(case((ProjectData.status == ProjectStatus.IN_PROGRESS, 1), else_=0)).label("in_progress"),
                func.sum(case((ProjectData.status == ProjectStatus.COMPLETED, 1), else_=0)).label("completed"),
                func.sum(case((ProjectData.status == ProjectStatus.CANCELLED, 1), else_=0)).label("cancelled"),
                func.sum(case((ProjectData.status == ProjectStatus.ON_HOLD, 1), else_=0)).label("on_hold"),
            )
            .select_from(Project)
            .join(ProjectData, ProjectData.project_id == Project.id)
            .where(*counts_conditions)
        )
        row = (await self.db.execute(counts_query)).one()

        total = row.total or 0
        status_counts = ProjectStatusCounts(
            planning=row.planning or 0,
            in_progress=row.in_progress or 0,
            completed=row.completed or 0,
            cancelled=row.cancelled or 0,
            on_hold=row.on_hold or 0,
        )

        # 2. Страница проектов
        order_col = self.ALLOWED_ORDER_FIELDS.get(filters.order_by, Project.create_at)
        order_expr = order_col.desc() if filters.order_desc else order_col.asc()

        query = (
            select(Project)
            .options(
                joinedload(Project.data),
                joinedload(Project.card),
            )
            .join(ProjectData, ProjectData.project_id == Project.id)
            .where(*base_conditions)
            .order_by(order_expr)
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(query)
        projects = result.unique().scalars().all()
        
        # 3. Формируем ответы с финансовыми итогами
        items = []
        for project in projects:
            project_response = ProjectResponse.model_validate(project)
            
            # Рассчитываем финансовые итоги
            financial_summary = self._calculate_financial_summary(project)
            project_response.financial_summary = financial_summary
            
            items.append(project_response)

        global_financial = await self.get_total_financial_summary(filters=filters)

        return ProjectListResponse(
            items=items,
            total=total,
            page=(skip // limit) + 1 if limit > 0 else 1,
            page_size=limit,
            status_counts=status_counts,
            global_financial= global_financial
        )


    def _calculate_financial_summary(self, project: Project) -> ProjectFinancialSummary:
        """
        Рассчитать итоговые финансовые данные проекта
        """
        total_expenses = 0.0
        total_replenishments = 0.0
        
        if project.data and project.data.finances:
            finances_data = project.data.finances
            
            # Подсчет расходов
            if finances_data.get("expenses"):
                for expense in finances_data["expenses"]:
                    if isinstance(expense, dict):
                        total_expenses += expense.get("amount", 0)
                    elif hasattr(expense, 'amount'):
                        total_expenses += expense.amount
            
            # Подсчет пополнений
            if finances_data.get("replenishments"):
                for replenishment in finances_data["replenishments"]:
                    if isinstance(replenishment, dict):
                        total_replenishments += replenishment.get("amount", 0)
                    elif hasattr(replenishment, 'amount'):
                        total_replenishments += replenishment.amount
        
        balance = total_replenishments - total_expenses
        
        return ProjectFinancialSummary(
            total_expenses=round(total_expenses, 2),
            total_replenishments=round(total_replenishments, 2),
            balance=round(balance, 2)
        )
    
    async def get_project_full_info(self, project_id: int) -> ProjectFullResponse:
        """
        Получить полную информацию о проекте включая данные, участников и вложения
        """
        query = (
            select(Project)
            .options(
                joinedload(Project.data),
                joinedload(Project.card),
                selectinload(Project.attachments),
                joinedload(Project.task_board).options(
                    selectinload(TaskBoard.board_users)
                )
            )
            .where(Project.id == project_id)
        )
        
        result = await self.db.execute(query)
        project = result.unique().scalar_one_or_none()
        
        if not project:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
            
        # Преобразование основных данных
        project_response = ProjectResponse.model_validate(project)
        
        # Автоматическое создание доски задач при её отсутствии
        if not project.task_board:
            try:
                from ....task.task_boards.services.task_board_service import TaskBoardService, TaskBoardCreate
                taskBoardService = TaskBoardService(self.db)
                await taskBoardService.create_board(TaskBoardCreate(name=project.name, project_id=project.id))
                await self.db.commit()
                # Перезагружаем проект с доской
                result = await self.db.execute(query)
                project = result.unique().scalar_one_or_none()
                if not project:
                    raise ProjectNotFoundException(f"Проект с ID {project_id} не найден после создания доски")
            except Exception as e:
                await self.db.rollback()
                raise HTTPException(
                    status_code=500,
                    detail=f"Не удалось создать доску задач для проекта: {str(e)}"
                )
        
        # Преобразование пользователей
        users_response = []
        if project.task_board and project.task_board.board_users:
            users_response = await self._enrich_members(project.task_board.board_users)
            
        # Преобразование вложений
        attachments_response = await self._enrich_attachments(project.attachments)
        
        return ProjectFullResponse(
            project=project_response,
            users=users_response,
            attachments=attachments_response
        )
    
    
    async def get_project(self, project_id: int) -> ProjectResponse:
            """
            Получить полную информацию о проекте включая данные, участников и вложения
            """
            query = (
                select(Project)
                .options(
                    joinedload(Project.data),
                    joinedload(Project.task_board)
                )
                .where(Project.id == project_id)
            )
            
            result = await self.db.execute(query)
            project = result.unique().scalar_one_or_none()
            
            if not project:
                raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
                
            # Преобразование основных данных
            project_response = ProjectResponse.model_validate(project)
            
            # Автоматическое создание доски задач при её отсутствии
            if not project.task_board:
                try:
                    from ....task.task_boards.services.task_board_service import TaskBoardService, TaskBoardCreate
                    taskBoardService = TaskBoardService(self.db)
                    await taskBoardService.create_board(TaskBoardCreate(name=project.name, project_id=project.id))
                    await self.db.commit()
                    # Перезагружаем проект с доской
                    result = await self.db.execute(query)
                    project = result.unique().scalar_one_or_none()
                    if not project:
                        raise ProjectNotFoundException(f"Проект с ID {project_id} не найден после создания доски")
                except Exception as e:
                    await self.db.rollback()
                    raise HTTPException(
                        status_code=500,
                        detail=f"Не удалось создать доску задач для проекта: {str(e)}"
                    )
            
            # Преобразование пользователей
            
            return project_response
    
    async def create_project(self, project_data: ProjectCreate) -> ProjectResponse:
        """
        Создать новый проект
        """
        try:
            # Создание основного объекта проекта
            new_project = Project(
                name=project_data.name,
                is_active=True
            )
            
            # Если есть дополнительные данные
            if project_data.data:
                initiator_id = None
                if project_data.data.initiator_id:
                    initiator_id= (await self._user_profile_service.get_profile(normalise_employee_id(project_data.data.initiator_id))).employee_id
                manager_id = None
                if project_data.data.manager_id:
                    manager_id= (await self._user_profile_service.get_profile(normalise_employee_id(project_data.data.manager_id))).employee_id
                new_project.data = ProjectData(
                    big_description=project_data.data.big_description,
                    start_date=project_data.data.start_date,
                    end_date=project_data.data.end_date,
                    initiator_id=initiator_id,
                    manager_id=manager_id,
                    finances=project_data.data.finances.model_dump() if project_data.data.finances else None,
                    status=project_data.data.status,      # Enum объект
                    priority=project_data.data.priority,  # Enum объект
                )
            
            self.db.add(new_project)
            await self.db.flush()  # Получаем ID проекта

            try:
                from ....task.task_boards.services.task_board_service import TaskBoardService, TaskBoardCreate
                taskBoardService = TaskBoardService(self.db)
                await taskBoardService.create_board(TaskBoardCreate(name=new_project.name, project_id=new_project.id))
            except Exception as e:
                await self.db.rollback()
                raise HTTPException(
                    status_code=500,
                    detail=f"Не удалось создать доску задач для проекта: {str(e)}"
                )
            
            await self.db.commit()
            await self.db.refresh(new_project, ['data'])
            
            
            # Добавляем инициатора
            if project_data.data.initiator_id:
                await self.add_project_member(project_id = new_project.id, 
                    member_data = ProjectMemberAdd(employee_id= project_data.data.initiator_id, role= "initiator"))
            
            # Добавляем менеджера
            if project_data.data.manager_id:
                await self.add_project_member(project_id = new_project.id, 
                    member_data = ProjectMemberAdd(employee_id= project_data.data.manager_id, role= "manager"))

            return ProjectResponse.model_validate(new_project)
            
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(f"Ошибка при создании проекта: {str(e)}")

    async def update_project(
        self, 
        project_id: int, 
        project_data: ProjectUpdate
    ) -> ProjectResponse:
        """
        Обновить информацию о проекте
        """
        query = select(Project).where(Project.id == project_id).options(
            joinedload(Project.data)
        )
        result = await self.db.execute(query)
        project = result.scalar_one_or_none()
        
        if not project:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
            
        try:
            # Обновление основных полей
            if project_data.name is not None:
                project.name = project_data.name
            if project_data.is_active is not None:
                project.is_active = project_data.is_active
                
            # Обновление дополнительных данных
            if project_data.data:
                if not project.data:
                    project.data = ProjectData(project_id=project.id)
                
                data = project_data.data
                if data.big_description is not None:
                    project.data.big_description = data.big_description
                if data.start_date is not None:
                    project.data.start_date = data.start_date
                if data.end_date is not None:
                    project.data.end_date = data.end_date
                if data.initiator_id is not None:
                    initiator= await self._user_profile_service.get_profile(normalise_employee_id(project_data.data.initiator_id))
                    project.data.initiator_id = initiator.employee_id
                if data.manager_id is not None:
                    manager= await self._user_profile_service.get_profile(normalise_employee_id(project_data.data.manager_id))
                    project.data.manager_id = manager.employee_id
                if data.finances is not None:
                    project.data.finances = data.finances.model_dump()
                if data.priority is not None:
                    project.data.priority = data.priority      # Enum объект
                if data.status is not None:
                    project.data.status = data.status          # Enum объект
            
            await self.db.flush()
            project.touch()
            await self.db.commit()
            await self.db.refresh(project, ['data'])
            
                        # Добавляем инициатора
            if project_data.data.initiator_id:
                await self.add_project_member(project_id = project.id, 
                    member_data = ProjectMemberAdd(employee_id= project_data.data.initiator_id, role= "initiator"))
            
            # Добавляем менеджера
            if project_data.data.manager_id:
                await self.add_project_member(project_id = project.id, 
                    member_data = ProjectMemberAdd(employee_id= project_data.data.manager_id, role= "manager"))
            
            return ProjectResponse.model_validate(project)
            
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(f"Ошибка при обновлении проекта: {str(e)}")

    async def soft_delete_project(self, project_id: int) -> None:
        """
        Мягко удалить проект (пометить как удаленный)
        """
        query = select(Project).where(Project.id == project_id)
        result = await self.db.execute(query)
        project = result.scalar_one_or_none()
        
        if not project:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
            
        try:
            project.is_active = False
            project.remove_at = datetime.now(timezone.utc)
            project.touch()
            
            await self.db.commit()
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(f"Ошибка при удалении проекта: {str(e)}")

    async def hard_delete_project(self, project_id: int) -> None:
        """
        Полностью удалить проект из базы данных
        """
        query = select(Project).where(Project.id == project_id)
        result = await self.db.execute(query)
        project = result.scalar_one_or_none()
        
        if not project:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
            
        try:
            await self.db.delete(project)
            await self.db.commit()
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(f"Ошибка при полном удалении проекта: {str(e)}")

    async def get_project_members(self, project_id: int) -> List[ProjectMemberResponse]:
        """Получить список участников проекта"""
        project_query = select(Project).options(joinedload(Project.task_board)).where(Project.id == project_id)
        result = await self.db.execute(project_query)
        project = result.unique().scalar_one_or_none()
        
        if not project:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
            
        if not project.task_board:
            return []
            
        try:
            query = (
                select(TaskBoardUser)
                .where(TaskBoardUser.board_id == project.task_board.id)
                .where(TaskBoardUser.is_active == True)
            )
            result = await self.db.execute(query)
            users = result.scalars().all()
            
            return await self._enrich_members(users)
            
        except SQLAlchemyError as e:
            raise ProjectUsersLoadException(f"Ошибка при загрузке участников: {str(e)}")

    async def add_project_member(
        self, 
        project_id: int, 
        member_data: ProjectMemberAdd
    ) -> ProjectMemberResponse:
        """
        Добавить пользователя в проект
        """
        query = (
            select(Project)
            .options(joinedload(Project.task_board))
            .where(Project.id == project_id)
        )
        
        result = await self.db.execute(query)
        project = result.unique().scalar_one_or_none()
        
        if not project:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
            
        if not project.task_board:
            raise ProjectNotFoundException("У проекта отсутствует доска задач")
            
        try:
            member_data.employee_id = normalise_employee_id(member_data.employee_id)
            
            user =  await self._user_profile_service.get_profile(member_data.employee_id)     

            # Проверка, нет ли уже такого пользователя
            existing_query = select(TaskBoardUser).where(
                TaskBoardUser.board_id == project.task_board.id,
                TaskBoardUser.employee_id == user.employee_id
            )
            existing = (await self.db.execute(existing_query)).scalar_one_or_none()
            
            if existing:
                enriched = await self._enrich_members([existing])
                return enriched[0]

            # Получение имени из ZUP
            zup = await self._user_profile_service.get_zup_info(member_data.employee_id)
            if not zup:
                raise HTTPException(404, f"Сотрудник {member_data.employee_id} не найден в ZUP")

            full_name = " ".join(
                filter(None, [zup.last_name, zup.first_name, zup.middle_name])
            ) or member_data.employee_id

            new_member = TaskBoardUser(
                board_id=project.task_board.id,
                employee_id=member_data.employee_id,
                name=full_name,
                role=member_data.role,
                permissions={},
            )

            self.db.add(new_member)
            await self.db.commit()
            await self.db.refresh(new_member)

            enriched = await self._enrich_members([new_member])
            return enriched[0]
            
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(f"Ошибка при добавлении участника: {str(e)}")

    async def remove_project_member(
        self, 
        project_id: int, 
        employee_id: str
    ) -> None:
        """Удалить пользователя из проекта"""
        employee_id = normalise_employee_id(employee_id)
        project_query = select(Project).options(joinedload(Project.task_board)).where(Project.id == project_id)
        result = await self.db.execute(project_query)
        project = result.unique().scalar_one_or_none()
        
        if not project or not project.task_board:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден или не имеет доски")
            
        try:
            query = select(TaskBoardUser).where(
                TaskBoardUser.board_id == project.task_board.id,
                TaskBoardUser.employee_id == employee_id
            )
            result = await self.db.execute(query)
            member = result.scalar_one_or_none()
            
            if member:
                await self.db.delete(member)
                await self.db.commit()
                
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(f"Ошибка при удалении участника: {str(e)}")

    async def update_member_permissions(
        self, 
        project_id: int, 
        employee_id: str,
        permissions_data: MemberPermissionsUpdate
    ) -> ProjectMemberResponse:
        """Обновить права доступа пользователя в проекте"""
        employee_id = normalise_employee_id(employee_id)
        project_query = select(Project).options(joinedload(Project.task_board)).where(Project.id == project_id)
        result = await self.db.execute(project_query)
        project = result.unique().scalar_one_or_none()
        
        if not project or not project.task_board:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден или не имеет доски")
            
        try:
            query = select(TaskBoardUser).where(
                TaskBoardUser.board_id == project.task_board.id,
                TaskBoardUser.employee_id == employee_id
            )
            result = await self.db.execute(query)
            member = result.scalar_one_or_none()
            
            if not member:
                raise ProjectNotFoundException(f"Участник {employee_id} не найден в проекте")
                
            member.permissions = permissions_data.permissions
            await self.db.commit()
            await self.db.refresh(member)
            
            enriched = await self._enrich_members([member])
            return enriched[0]
            
        except SQLAlchemyError as e:
            await self.db.rollback()
            raise ProjectPersistenceException(f"Ошибка при обновлении прав: {str(e)}")

    async def upload_attachment(
        self, project_id: int, file: UploadFile,
        upploader_id: str, description: str, metadata: dict | None = None
    ) -> AttachmentResponse:
        if upploader_id == '0000000000':
            upploader_id = None
        att = await AttachmentService.create_attachment(
            self.db, project_id, file=file, metadata=metadata,
            upploader_id=upploader_id, description=description,
        )
        enriched = await self._enrich_attachments([att])
        return enriched[0]

    async def get_attachments(self, project_id: int) -> AttachmentListResponse:
        atts = await AttachmentService.get_attachments_by_project(self.db, project_id)
        items = await self._enrich_attachments(atts)
        return AttachmentListResponse(items=items, total=len(items))

    async def delete_attachment(self, project_id: int, attachment_id: int):
        return await AttachmentService.delete_attachment(self.db, attachment_id)

    async def get_attachment(self, project_id: int, attachment_id: int) -> AttachmentResponse:
        att = await AttachmentService.get_attachment_by_id(self.db, attachment_id)
        if not att or att.project_id != project_id:
            raise ProjectNotFoundException(
                f"Вложение {attachment_id} не найдено в проекте {project_id}"
            )
        enriched = await self._enrich_attachments([att])
        return enriched[0]

    async def download_attachment(self, project_id: int, attachment_id: int):
        return await AttachmentService.download_attachment(
            self.db, attachment_id=attachment_id, project_id=project_id
        )

    async def get_project_timestamp(self, project_id: int) -> TimestampResponse:
        """
        Получить временную метку последнего изменения проекта
        """
        query = select(Project.last_activity_at).where(Project.id == project_id)
        result = await self.db.execute(query)
        timestamp = result.scalar_one_or_none()
        
        if not timestamp:
            raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
            
        return TimestampResponse(timestamp=timestamp)

    async def get_task_board_timestamp(self, project_id: int) -> TimestampResponse:
        """
        Получить временную метку последнего изменения доски задач
        """
        project_query = select(Project).options(joinedload(Project.task_board)).where(Project.id == project_id)
        project = (await self.db.execute(project_query)).scalar_one_or_none()
        
        if not project or not project.task_board:
            raise ProjectNotFoundException(f"Проект или доска не найдены")
            
        return TimestampResponse(timestamp=project.task_board.last_activity_at)
    
        
        
    async def get_board(self, project_id: int):
            """
            Получить полную информацию о проекте включая данные, участников и вложения
            """
            query = (
                select(Project)
                .options(
                    joinedload(Project.data),
                    joinedload(Project.card),
                    selectinload(Project.attachments),
                    joinedload(Project.task_board).options(
                        selectinload(TaskBoard.board_users),
                        selectinload(TaskBoard.columns),
                        selectinload(TaskBoard.tasks).options(
                            selectinload(Task.assigned_users))
                    )
                )
                .where(Project.id == project_id)
            )
            
            result = await self.db.execute(query)
            project = result.unique().scalar_one_or_none()
            
            if not project:
                raise ProjectNotFoundException(f"Проект с ID {project_id} не найден")
                
            # Преобразование основных данных
            
            return project