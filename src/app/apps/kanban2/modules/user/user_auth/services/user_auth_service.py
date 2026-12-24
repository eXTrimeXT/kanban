import logging
from typing import Optional

from fastapi import HTTPException, status

from ...user_profile.services.UserProfile_service import UserProfileService
from src.core.security.jwt import create_access_token, create_refresh_token, decode_token
from ..schemas.user_auth import TokenPair

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, user_service: UserProfileService):
        self.user_service = user_service

    async def authenticate_by_gps(self, gps_token: str, employee_id: str) -> TokenPair:
        """
        Аутентификация через GPS.
        Возвращает пару токенов при успехе или выбрасывает 401.
        """
        # Локальный импорт, чтобы избежать циклической зависимости
        from ......user_auth.gps_auth.servise import decode_token as gps_decode_token
        from src.core.utils.normalise_employee_id import normalise_employee_id

        # 1. Декодируем GPS-токен
        try:
            user_data = dict(gps_decode_token(gps_token))
        except Exception as exc:
            logger.warning("Не удалось декодировать GPS-токен: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid GPS token",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user_data:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Empty GPS token payload",
            )

        # 2. Проверяем, что логин из токена совпадает с employee_id из запроса
        token_login = user_data.get("login")
        if not token_login:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="GPS token does not contain login",
            )

        if normalise_employee_id(token_login) != normalise_employee_id(employee_id):
            logger.warning(
                "Несовпадение логина: token=%s, employee_id=%s",
                token_login, employee_id,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Employee ID does not match GPS token",
            )

        # 3. Ищем пользователя в БД
        try:
            user = await self.user_service.get_profile(employee_id)
        except Exception as exc:
            logger.exception("Ошибка при поиске пользователя %s", employee_id)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Internal error while fetching user",
            ) from exc

        if not user:
            logger.warning("Пользователь %s не найден", employee_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        if not getattr(user, "is_active", True):
            logger.warning("Пользователь %s деактивирован", employee_id)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is deactivated",
            )

        # 4. Генерируем пару токенов
        return self._generate_token_pair(user.employee_id)

    async def refresh_tokens(self, refresh_token: str) -> TokenPair:
        """
        Обновление токенов по refresh_token.
        При валидном refresh_token выдается новая пара (access + refresh).
        """
        if not refresh_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Refresh token is required",
            )

        payload = decode_token(refresh_token)
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token is not a refresh token",
            )

        user_employee_id = payload.get("sub")
        if user_employee_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
            )

        user = await self.user_service.get_profile(user_employee_id)
        if not user or not getattr(user, "is_active", True):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User no longer exists or is deactivated",
            )

        return self._generate_token_pair(user.employee_id)

    def _generate_token_pair(self, user_employee_id: str) -> TokenPair:
        subject = str(user_employee_id)
        
        access_token = create_access_token({"sub": subject, "type": "access"})
        refresh_token = create_refresh_token({"sub": subject})
        
        logger.info("Сгенерированы токены для пользователя: %s", subject)
        
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
        )