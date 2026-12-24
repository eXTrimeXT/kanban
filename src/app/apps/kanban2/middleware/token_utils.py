import logging
import os
from typing import Optional, Dict, Any

from src.core.security.jwt import decode_token
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)

ANONYMOUS_EMPLOYEE_ID = "0000000000"

# Флаг режима разработки (можно вынести в .env файл)
ALLOW_ANONYMOUS_IN_DEV = os.getenv("ALLOW_ANONYMOUS", "False").lower() in ("true", "1", "yes")


def verify_token_from_header(
    auth_header: Optional[str], 
    require_auth: bool = True,
    allow_anonymous_dev: bool = ALLOW_ANONYMOUS_IN_DEV
) -> Dict[str, Any]:
    """
    Универсальная функция проверки токена из заголовка Authorization.
    
    Args:
        auth_header: Значение заголовка Authorization
        require_auth: Если True - требует валидный токен
        allow_anonymous_dev: Если True и нет токена - разрешает анонимный доступ (для dev)
        
    Returns:
        Словарь с employee_id, payload и флагом is_anonymous
    """
    result = {
        "employee_id": ANONYMOUS_EMPLOYEE_ID,
        "payload": None,
        "is_anonymous": True
    }
    
    # Если токена нет
    if not auth_header or not auth_header.startswith("Bearer "):
        if require_auth:
            # В режиме разработки можно разрешить анонимов даже при require_auth=True
            if allow_anonymous_dev:
                logger.warning("Разрешен анонимный доступ (режим разработки)")
                return result
            
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Требуется аутентификация",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return result
    
    token = auth_header[7:].strip()
    
    try:
        payload = decode_token(token)
        if not payload:
            raise ValueError("Empty payload")
            
        employee_id = payload.get("sub")
        if not employee_id:
            raise ValueError("Missing sub in payload")
            
        result["employee_id"] = str(employee_id)
        result["payload"] = payload
        result["is_anonymous"] = False
        
        logger.debug("Токен успешно проверен для пользователя: %s", employee_id)
        return result
        
    except Exception as exc:
        if require_auth and not allow_anonymous_dev:
            logger.exception("Ошибка проверки токена")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Невалидный или истекший токен"
            )
        else:
            # В режиме разработки при ошибке токена возвращаем анонима
            if allow_anonymous_dev:
                logger.warning("Ошибка токена, но разрешен анонимный доступ (dev): %s", exc)
                return result
            
            if require_auth:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Невалидный или истекший токен"
                )
            return result