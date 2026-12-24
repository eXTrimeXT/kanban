import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database.connection import get_db
from ..services.user_auth_service import AuthService
from ...user_profile.services.UserProfile_service import UserProfileService
from ..schemas.user_auth import RefreshTokenRequest, TokenResponse
from ..dependencies.user_auth import get_current_user
from ...user_profile.schemas.UserProfile import UserProfileFullResponse

logger = logging.getLogger(__name__)

router = APIRouter()


def get_auth_service(session: AsyncSession = Depends(get_db)) -> AuthService:
    """Создаёт AuthService с настоящим UserProfileService."""
    user_service = UserProfileService(session)
    return AuthService(user_service)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Авторизация во внешней GPS-системе",
    responses={
        401: {"description": "Невалидный GPS-токен или несовпадение employee_id"},
        403: {"description": "Пользователь деактивирован"},
        404: {"description": "Пользователь не найден"},
    },
)
async def login(
    gps_token: str,
    employee_id: str,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """
    Выполняет внешнюю авторизацию и возвращает JWT-токен.
    """
    if not gps_token or not employee_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="gps_token and employee_id are required",
        )

    try:
        resp = await service.authenticate_by_gps(gps_token, employee_id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Неожиданная ошибка при аутентификации по GPS")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during GPS authentication",
        ) from exc

    if resp is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service returned no tokens",
        )
    return resp


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Обновление токенов",
    responses={401: {"description": "Невалидный или истёкший refresh_token"}},
)
async def refresh_tokens(
    body: RefreshTokenRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    """
    Принимает refresh_token и возвращает новую пару access + refresh токенов.
    Старый refresh_token становится недействительным (ротация).
    """
    try:
        return await service.refresh_tokens(body.refresh_token)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Неожиданная ошибка при обновлении токенов")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during token refresh",
        ) from exc


@router.get(
    "/me",
    summary="Текущий пользователь",
    response_model = UserProfileFullResponse,
    responses={401: {"description": "Невалидный или отсутствующий access_token"}},
)
async def get_me(
    user = Depends(get_current_user),
    require_auth: bool = True, 
    db: AsyncSession = Depends(get_db),
):
    """
    Возвращает профиль текущего аутентифицированного пользователя.
    Требует валидный access_token в заголовке Authorization: Bearer <token>.
    """
    if not(require_auth):
        
        result = UserProfileFullResponse()
        return result
    from ...user_profile.services.UserProfile_service import UserProfileService
    userProfileService = UserProfileService(db)
    user_info = await userProfileService.get_profile(user['employee_id'])

    return user_info

