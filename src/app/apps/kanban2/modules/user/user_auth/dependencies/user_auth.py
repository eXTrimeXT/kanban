import logging
from typing import Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer

from src.core.security.jwt import decode_token
from ...user_profile.services.UserProfile_service import UserProfileService
from src.core.database.connection import get_db

logger = logging.getLogger(__name__)

# auto_error=False позволяет обрабатывать отсутствие токена вручную
security = HTTPBearer(auto_error=False)

# Константа для анонимного пользователя
ANONYMOUS_EMPLOYEE_ID = "0000000000"


def get_current_user(
    credentials=Depends(security),
    require_auth: bool = True  # Переключатель: True - токен обязателен, False - опционален
) -> dict:
    """
    Извлекает employee_id из токена через стандартный механизм HTTPBearer.
    
    Args:
        credentials: Данные авторизации из заголовка
        require_auth: Если True - токен обязателен, если False - опционален
        
    Returns:
        Словарь с employee_id
        
    Raises:
        HTTPException: Если токен требуется, но отсутствует или невалиден
    """
    if credentials is None:
        if require_auth:
            logger.warning("Токен не предоставлен (требуется аутентификация)")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Требуется аутентификация",
                headers={"WWW-Authenticate": "Bearer"},
            )
        else:
            logger.info("Токен не предоставлен (опциональная аутентификация)")
            return {"employee_id": ANONYMOUS_EMPLOYEE_ID}
    
    token = credentials.credentials
    
    try:
        payload = decode_token(token)
        logger.info("Decoded payload: %r", payload)
    except Exception as exc:
        if require_auth:
            logger.exception("Ошибка декодирования токена (требуется аутентификация)")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        else:
            logger.warning("Ошибка декодирования токена (опциональная аутентификация): %s", exc)
            return {"employee_id": ANONYMOUS_EMPLOYEE_ID}
    
    if not payload:
        if require_auth:
            logger.warning("decode_token вернул пустой payload (требуется аутентификация)")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        else:
            logger.warning("decode_token вернул пустой payload (опциональная аутентификация)")
            return {"employee_id": ANONYMOUS_EMPLOYEE_ID}
    
    employee_id = payload.get("sub")
    
    if not employee_id:
        if require_auth:
            logger.warning("Token missing employee_id (требуется аутентификация)")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing employee_id"
            )
        else:
            logger.warning("Token missing employee_id (опциональная аутентификация)")
            return {"employee_id": ANONYMOUS_EMPLOYEE_ID}
    
    logger.info("employee_id from sub: %r", employee_id)
    return {"employee_id": str(employee_id)}


def get_current_user_optional(
    credentials=Depends(security)
) -> dict:
    """
    Опциональная версия get_current_user - токен не обязателен.
    Если токена нет или он невалиден, возвращает anonymous employee_id.
    """
    return get_current_user(credentials=credentials, require_auth=False)


def get_current_user_required(
    credentials=Depends(security)
) -> dict:
    """
    Обязательная версия get_current_user - токен должен быть валидным.
    Если токена нет или он невалиден, выбрасывает 401.
    """
    return get_current_user(credentials=credentials, require_auth=True)


async def get_employee_id_from_request(request: Request) -> str:
    """
    Получить employee_id из request.state (установлено AuthMiddleware)
    """
    employee_id = getattr(request.state, 'employee_id', None)
    
    if not employee_id:
        logger.warning("employee_id not found in request.state")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется аутентификация"
        )
    
    return employee_id