from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.utils.normalise_employee_id import normalise_employee_id
from src.app.apps.zup.database.zup_connection import get_db_zup as get_zup_db
from src.app.apps.zup.users.services import EmployeeService
from src.app.apps.zup.users.schemas import EmployeeResponse

from ..models.UserProfile import UserProfile
from ..schemas.UserProfile import (
    UserProfileBase,
    # BaseUserProfileResponse,
    UserProfileFullResponse,
    UserProfileListResponse,
    UserProfileCreate,
    UserProfileResponse,
    UserProfileUpdate,
)
from src.app.apps.kanban2.exceptions.ConflictError import ConflictError
from contextlib import asynccontextmanager


class UserProfileService:
    def __init__(self, db_session: AsyncSession):
        self.db = db_session

    # ---------- ZUP ----------

    @staticmethod
    @asynccontextmanager
    async def _get_zup_session():
        """Обёртка над get_zup_db для использования вне Depends()."""
        gen = get_zup_db()
        session = await gen.__anext__()
        try:
            yield session
        finally:
            try:
                await gen.aclose()
            except StopAsyncIteration:
                pass

    async def get_zup_info(self, employee_id: str) -> Optional[EmployeeResponse]:
        async with self._get_zup_session() as zup_session:
            return await EmployeeService.get_employee_by_id(
                zup_session, normalise_employee_id(employee_id)
            )
    
    async def get_zup_info_list(self, employee_ids: List[str]) ->List[ Optional[EmployeeResponse]]:
        async with self._get_zup_session() as zup_session:
            employee_ids = [normalise_employee_id(item) for item in employee_ids]
            return await EmployeeService.get_employees_by_ids(
                zup_session, employee_ids
            )
    
    async def search_zup_embloyees(self, q: str, limit: int) -> List[ Optional[EmployeeResponse]]:
        async with self._get_zup_session() as zup_session:
            results = await EmployeeService.search_employees_by_name(
                session=zup_session,   # ← ВАЖНО: раньше сессия не передавалась!
                q=q,
                limit=limit,
            )
            return results
            
    
    # -------- model ---------

    async def _get_model(self, employee_id: str) -> Optional[UserProfile]:
        result = await self.db.execute(
            select(UserProfile).where(
                UserProfile.employee_id == normalise_employee_id(employee_id)
            )
        )
        return result.scalar_one_or_none()

    async def _get_model_or_404(self, employee_id: str) -> UserProfile:
        model = await self._get_model(employee_id)
        if not model:
            raise HTTPException(404, f"Профиль пользователя {employee_id} не найден")
        return model


    # ---------- CRUD ----------

    async def get_all(
        self,
        skip: int = 0,
        limit: int = 100,
        is_active: Optional[bool] = None,
    ) -> UserProfileListResponse:
        # 1. Считаем total и тянем страницу профилей
        base = select(UserProfile)
        if is_active is not None:
            base = base.where(UserProfile.is_active == is_active)

        total = await self.db.scalar(
            select(func.count()).select_from(base.subquery())
        )
        rows = (
            await self.db.execute(base.offset(skip).limit(limit))
        ).scalars().all()

        if not rows:
            return UserProfileListResponse(items=[], total=total or 0)

        # 2. Один batch-запрос в ZUP
        employee_ids = [r.employee_id for r in rows]
        zup_list = await self.get_zup_info_list(employee_ids)
        # zup_list: List[Optional[EmployeeResponse]] — в порядке employee_ids

        zup_map: Dict[str, EmployeeResponse] = {
            emp.employee_id: emp
            for emp in zup_list
            if emp is not None
        }

        # 3. Склеиваем профиль + ZUP
        items: List[UserProfileFullResponse] = []
        for r in rows:
            profile = UserProfileResponse.model_validate(r)
            zup = zup_map.get(r.employee_id)
            if zup is None:
                # сотрудник есть в kanban, но не найден в ZUP — решаем, что делать
                # вариант A: пропустить
                # continue
                # вариант B: вернуть только профиль (ZUP-поля = None)
                items.append(
                    UserProfileFullResponse.model_validate(profile.model_dump())
                )
                continue

            items.append(
                UserProfileFullResponse.model_validate(
                    {**profile.model_dump(), **zup.model_dump()}
                )
            )

        return UserProfileListResponse(items=items, total=total or 0)


    async def get_profile(self, employee_id: str) -> UserProfileResponse:
        employee_id = normalise_employee_id(employee_id)
        model = await self._get_model(employee_id)
        if not model:
            model = await self.create(UserProfileCreate(
                employee_id= employee_id,
                role= "user",
                is_active= True,
            ))
        result = UserProfileResponse.model_validate(model)
        
        zup_result = await self.get_zup_info(employee_id)
        full = UserProfileFullResponse.model_validate(
        {**result.model_dump(), **zup_result.model_dump()}
)
        return full

    async def get_profiles_by_ids(
        self,
        employee_ids: List[str],
    ) -> List[Optional[UserProfileFullResponse]]:
        """
        Как get_profiles_by_ids, но для отсутствующих в kanban
        создаёт профиль с role='user', is_active=True.
        Если сотрудника нет в ZUP — возвращает None (не создаём «мёртвые» профили).
        """
        if not employee_ids:
            return []

        normalized_ids = [normalise_employee_id(eid) for eid in employee_ids]

        # 1. Что уже есть в kanban
        result = await self.db.execute(
            select(UserProfile).where(UserProfile.employee_id.in_(normalized_ids))
        )
        profile_map: Dict[str, UserProfile] = {
            p.employee_id: p for p in result.scalars().all()
        }

        # 2. Кого нет — проверяем в ZUP
        missing_ids = [eid for eid in normalized_ids if eid not in profile_map]
        zup_missing: List[Optional[EmployeeResponse]] = (
            await self.get_zup_info_list(missing_ids) if missing_ids else []
        )

        now = datetime.now(timezone.utc)
        created: List[UserProfile] = []
        for eid, zup_emp in zip(missing_ids, zup_missing):
            if zup_emp is None:
                continue  # нет в ZUP — не создаём
            model = UserProfile(
                employee_id=eid,
                role="user",
                is_active=True,
                create_at=now,
                update_at=now,
            )
            self.db.add(model)
            created.append(model)

        if created:
            await self.db.commit()
            for m in created:
                await self.db.refresh(m)
                profile_map[m.employee_id] = m

        # 3. Подтягиваем ZUP для всех, у кого есть профиль
        all_found_ids = [eid for eid in normalized_ids if eid in profile_map]
        zup_all = await self.get_zup_info_list(all_found_ids) if all_found_ids else []
        zup_map: Dict[str, EmployeeResponse] = {
            emp.employee_id: emp for emp in zup_all if emp is not None
        }

        # 4. Склейка
        items: List[Optional[UserProfileFullResponse]] = []
        for eid in normalized_ids:
            profile_model = profile_map.get(eid)
            if profile_model is None:
                items.append(None)
                continue
            profile = UserProfileResponse.model_validate(profile_model)
            zup = zup_map.get(eid)
            merged = profile.model_dump()
            if zup is not None:
                merged = {**merged, **zup.model_dump()}
            items.append(UserProfileFullResponse.model_validate(merged))

        return items

    async def create(self, payload: UserProfileCreate) -> UserProfileResponse:
        employee_id = normalise_employee_id(payload.employee_id)

        # Проверка на дубликат
        existing = await self._get_model(employee_id)
        if existing:
            raise ConflictError(
                f"Профиль пользователя {employee_id} уже существует"
            )

        # Проверка существования сотрудника в ZUP
        zup_employee = await self.get_zup_info(employee_id)
        if not zup_employee:
            raise HTTPException(
                404, f"Сотрудник {employee_id} не найден в ZUP"
            )

        data = payload.model_dump(exclude={"employee_id"})
        now = datetime.now(timezone.utc)
        model = UserProfile(
            employee_id=employee_id,
            **data,
            create_at=now,
            update_at=now,
        )
        self.db.add(model)
        await self.db.commit()
        await self.db.refresh(model)
        responce = UserProfileResponse.model_validate(model)
        return responce

    async def update(
        self, employee_id: str, payload: UserProfileUpdate
    ) -> UserProfileResponse:
        employee_id = normalise_employee_id(employee_id)
        await self._get_model_or_404(employee_id)

        data = payload.model_dump(exclude_unset=True)
        if data:
            data["update_at"] = datetime.now(timezone.utc)
            await self.db.execute(
                update(UserProfile)
                .where(UserProfile.employee_id == employee_id)
                .values(**data)
            )
            await self.db.commit()

        responce = UserProfileResponse.model_validate(await self._get_model(employee_id))
        return responce

    async def deactivate(self, employee_id: str) -> UserProfileResponse:
        employee_id = normalise_employee_id(employee_id)
        await self._get_model_or_404(employee_id)
        now = datetime.now(timezone.utc)
        await self.db.execute(
            update(UserProfile)
            .where(UserProfile.employee_id == employee_id)
            .values(is_active=False, remove_at=now, update_at=now)
        )
        await self.db.commit()
        
        responce = UserProfileResponse.model_validate(await self._get_model(employee_id))
        return responce

    async def delete(self, employee_id: str) -> None:
        employee_id = normalise_employee_id(employee_id)
        await self._get_model_or_404(employee_id)
        await self.db.execute(
            delete(UserProfile).where(UserProfile.employee_id == employee_id)
        )
        await self.db.commit()

    async def update_permissions(
        self, employee_id: str, permissions: Dict[str, Any]
    ) -> UserProfileResponse:
        employee_id = normalise_employee_id(employee_id)
        await self._get_model_or_404(employee_id)
        await self.db.execute(
            update(UserProfile)
            .where(UserProfile.employee_id == employee_id)
            .values(
                global_permissions=permissions,
                update_at=datetime.now(timezone.utc),
            )
        )
        await self.db.commit()
        
        responce = UserProfileResponse.model_validate(await self._get_model(employee_id))
        return responce