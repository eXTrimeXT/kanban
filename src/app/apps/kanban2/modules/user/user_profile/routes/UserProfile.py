from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from typing import List
from src.core.database.connection import get_db
from ..services.UserProfile_service import UserProfileService
from ..schemas.UserProfile import (
    UserProfileCreate,
    UserProfileUpdate,
    UserProfileResponse,
    UserProfileListResponse,
    UserProfileFullResponse,
    EmployeeResponse,
    # BaseUserProfileResponse,
)

router = APIRouter(responses={404: {"description": "Not found"}})


def get_user_profile_service(
    db: AsyncSession = Depends(get_db),
) -> UserProfileService:
    return UserProfileService(db)


# ---------- Список ----------
@router.get("/", response_model=UserProfileListResponse)
async def list_user_profiles(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    is_active: Optional[bool] = Query(None),
    service: UserProfileService = Depends(get_user_profile_service),
):
    """Список профилей с пагинацией."""
    responce = await service.get_all(skip=skip, limit=limit, is_active=is_active)
    return responce


# ---------- Получить по id ----------
@router.get("/{employee_id}", response_model=UserProfileFullResponse)
async def get_user_profile(
    employee_id: str,
    service: UserProfileService = Depends(get_user_profile_service),
):
    """Профиль пользователя по employee_id (только запись в нашей БД)."""
    profile = await service.get_profile(employee_id)
    if not profile:
        raise HTTPException(404, f"Профиль для сотрудника {employee_id} не найден")
    return profile

# ---------- Получить zup info по id ----------
@router.get("/{employee_id}/zup", response_model=Optional[EmployeeResponse])
async def get_user_zup(
    employee_id: str,
    service: UserProfileService = Depends(get_user_profile_service),
):
    """Профиль пользователя по employee_id (только запись в нашей БД)."""
    profile = await service.get_zup_info(employee_id)
    if not profile:
        raise HTTPException(404, f"Профиль для сотрудника {employee_id} не найден в zup")
    return profile

# ---------- Создать ----------
@router.post("/", response_model=UserProfileResponse, status_code=201)
async def create_user_profile(
    payload: UserProfileCreate,
    service: UserProfileService = Depends(get_user_profile_service),
):
    return await service.create(payload)


# ---------- Изменить ----------
@router.put("/{employee_id}", response_model=UserProfileResponse)
async def update_user_profile(
    employee_id: str,
    payload: UserProfileUpdate,
    service: UserProfileService = Depends(get_user_profile_service),
):
    return await service.update(employee_id, payload)


@router.patch("/{employee_id}/deactivate", response_model=UserProfileResponse)
async def deactivate_user_profile(
    employee_id: str,
    service: UserProfileService = Depends(get_user_profile_service),
):
    return await service.deactivate(employee_id)


# ---------- Удалить ----------
@router.delete("/{employee_id}", status_code=204)
async def delete_user_profile(
    employee_id: str,
    service: UserProfileService = Depends(get_user_profile_service),
):
    await service.delete(employee_id)
    return None

@router.post("/batch", response_model=List[Optional[UserProfileFullResponse]])
async def get_profiles_batch(
    employee_ids: List[str],
    service: UserProfileService = Depends(get_user_profile_service),
):
    return await service.get_profiles_by_ids(employee_ids)


@router.get(
    "/zup/search",
    response_model=list[EmployeeResponse],
    summary="Поиск сотрудников в ЗУП по ФИО",
)
async def search_zup_employees(
    q: str = Query(
        ...,
        min_length=3,
        max_length=100,
        description="Поисковая строка по ФИО (минимум 3 символа)",
        examples=["Иванов"],
    ),
    limit: int = Query(50, ge=1, le=200, description="Максимум результатов"),
    service: UserProfileService = Depends(get_user_profile_service),
):
    """
    Ищет сотрудников в ЗУП по подстроке ФИО без учёта регистра.
    Каждое слово запроса должно найтись хотя бы в одном из полей:
    last_name / first_name / middle_name.
    """
    return await service.search_zup_embloyees(q=q, limit=limit)