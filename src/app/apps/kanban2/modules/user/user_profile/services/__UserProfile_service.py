from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.utils.normalise_employee_id import normalise_employee_id
# from ......user_auth import UserService

from ..models.UserProfile import UserProfile
from ..schemas.UserProfile import (
    BaseUserInfoResponse,
    BaseUserProfileResponse,
    UserProfileCreate,
    UserProfileResponse,
    UserProfileUpdate,
)
from src.app.apps.kanban2.exceptions.ConflictError import ConflictError
import asyncio
class UserProfileService:
    """Управление профилями пользователей."""

    def __init__(self, db_session: AsyncSession):
        self.db = db_session
        # self.user_auth_service = UserService(self.db)

    # ---------- helpers ----------
    async def _normalize(self, employee_id: str) -> str:
        normalise_employee_id(employee_id)
        

    def _build_response(self, profile: UserProfile, zup_info) -> UserProfileResponse:
        """Профиль из БД + ФИО/департамент/должность из ЗУП."""
        return UserProfileResponse(
            employee_id=profile.employee_id,
            role=profile.role,
            global_permissions=profile.global_permissions,
            is_active=profile.is_active,
            create_at=profile.create_at,
            update_at=profile.update_at,
            remove_at=profile.remove_at,
            # PersonInfoMixin
            last_name=zup_info.last_name,
            first_name=zup_info.first_name,
            middle_name=zup_info.middle_name,
            last_name_en=zup_info.last_name_en,
            first_name_en=zup_info.first_name_en,
            middle_name_en=zup_info.middle_name_en,
            department=zup_info.department,      # ← строка, если есть в zup_info
            position=zup_info.position,          # ← строка, если есть в zup_info
            position_guid=zup_info.position_guid,
            department_guid=zup_info.department_guid,
        )


    async def _get_zup_info(self, employee_id: str):
        """Данные из ЗУП. Бросает 404, если сотрудника нет."""
        try:
            return await self.user_auth_service.get_user_full_info(employee_id)
        except Exception:
            raise HTTPException(
                404, f"Сотрудник с ID {employee_id} не найден в системе ЗУП"
            )

    async def _get_model(self, employee_id: str) -> Optional[UserProfile]:
        result = await self.db.execute(
            select(UserProfile).where(UserProfile.employee_id == employee_id)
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
    ) -> Tuple[List[UserProfileResponse], int]:
        base = select(UserProfile)
        if is_active is not None:
            base = base.where(UserProfile.is_active == is_active)

        total = await self.db.scalar(
            select(func.count()).select_from(base.subquery())
        )
        rows = (await self.db.execute(base.offset(skip).limit(limit))).scalars().all()

        # параллельно тянем ЗУП
        zup_infos = await asyncio.gather(
            *(self._get_zup_info(row.employee_id) for row in rows),
            return_exceptions=True,
        )

        items: List[UserProfileResponse] = []
        for row, zup in zip(rows, zup_infos):
            if isinstance(zup, Exception) or not zup or not zup.zup_info:
                # сотрудник пропал из ЗУП — отдаём профиль с пустыми ФИО
                items.append(self._build_response(row, _empty_zup()))
            else:
                items.append(self._build_response(row, zup.zup_info))

        return items, total or 0

    async def get_profile(self, employee_id: str) -> UserProfileResponse:
        employee_id = await self._normalize(employee_id)

        model = await self._get_model(employee_id)
        zup = await self._get_zup_info(employee_id)  # 404, если нет в ЗУП

        if not model:
            # ленивое создание
            now = datetime.now(timezone.utc)
            model = UserProfile(
                employee_id=employee_id,
                role="employee",
                global_permissions={},
                is_active=True,
                create_at=now,
                update_at=now,
            )
            self.db.add(model)
            try:
                await self.db.commit()
            except ConflictError:
                await self.db.rollback()
                model = await self._get_model(employee_id)
                if not model:
                    raise HTTPException(500, "Не удалось создать профиль")
            else:
                await self.db.refresh(model)

        return self._build_response(model, zup.zup_info)

    async def create(self, payload: UserProfileCreate) -> UserProfileResponse:
        employee_id = await self._normalize(payload.employee_id)

        if await self._get_model(employee_id):
            raise HTTPException(
                409, f"Профиль для сотрудника {employee_id} уже существует"
            )

        # проверяем, что сотрудник есть в ЗУП
        await self._get_zup_info(employee_id)

        model = UserProfile(
            employee_id=employee_id,
            role=payload.role,
            global_permissions=payload.global_permissions,
            is_active=payload.is_active,
            create_at=datetime.now(timezone.utc),
        )
        self.db.add(model)
        await self.db.commit()
        await self.db.refresh(model)
        return UserProfileResponse.model_validate(model)

    async def update(
        self, employee_id: str, payload: UserProfileUpdate
    ) -> UserProfileResponse:
        employee_id = await self._normalize(employee_id)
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

        return UserProfileResponse.model_validate(
            await self._get_model(employee_id)
        )

    async def deactivate(self, employee_id: str) -> UserProfileResponse:
        employee_id = await self._normalize(employee_id)
        await self._get_model_or_404(employee_id)
        now = datetime.now(timezone.utc)
        await self.db.execute(
            update(UserProfile)
            .where(UserProfile.employee_id == employee_id)
            .values(is_active=False, remove_at=now, update_at=now)
        )
        await self.db.commit()
        return UserProfileResponse.model_validate(
            await self._get_model(employee_id)
        )

    async def delete(self, employee_id: str) -> None:
        employee_id = await self._normalize(employee_id)
        await self._get_model_or_404(employee_id)
        await self.db.execute(
            delete(UserProfile).where(UserProfile.employee_id == employee_id)
        )
        await self.db.commit()

    async def update_permissions(
        self, employee_id: str, permissions: Dict[str, Any]
    ) -> UserProfileResponse:
        employee_id = await self._normalize(employee_id)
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
        return UserProfileResponse.model_validate(
            await self._get_model(employee_id)
        )

    # ---------- составные ответы ----------
    async def get_user_info(self, employee_id: str) -> Optional[BaseUserInfoResponse]:
        employee_id = await self._normalize(employee_id)
        zup = await self._get_zup_info(employee_id)
        if not zup or not zup.zup_info:
            return None
        zup_info = zup.zup_info
        profile = await self._get_model(employee_id)

        return BaseUserInfoResponse(
            guid=zup_info.guid,
            employee_id=zup_info.employee_id,
            email=zup_info.email,
            role=profile.role if profile else None,
            permissions=profile.global_permissions if profile else {},
            is_active=profile.is_active if profile else None,
            user=BaseUserProfileResponse(
                last_name=zup_info.last_name,
                first_name=zup_info.first_name,
                middle_name=zup_info.middle_name,
                last_name_en=zup_info.last_name_en,
                first_name_en=zup_info.first_name_en,
                middle_name_en=zup_info.middle_name_en,
                position_guid=zup_info.position_guid,
                department_guid=zup_info.department_guid,
                avatar_url=None,
                have_profile=profile is not None,
            ),
        )

    async def get_user_profile_data(
        self, employee_id: str
    ) -> Optional[BaseUserProfileResponse]:
        employee_id = await self._normalize(employee_id)
        zup = await self._get_zup_info(employee_id)
        if not zup or not zup.zup_info:
            return None
        z = zup.zup_info
        profile = await self._get_model(employee_id)
        return BaseUserProfileResponse(
            last_name=z.last_name,
            first_name=z.first_name,
            middle_name=z.middle_name,
            last_name_en=z.last_name_en,
            first_name_en=z.first_name_en,
            middle_name_en=z.middle_name_en,
            position_guid=z.position_guid,
            department_guid=z.department_guid,
            avatar_url=None,
            have_profile=profile is not None,
        )