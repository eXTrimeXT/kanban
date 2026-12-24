import logging
from typing import List, Optional
from fastapi import Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .token_utils import verify_token_from_header

logger = logging.getLogger(__name__)


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware для проверки токена авторизации.
    Позволяет исключить определенные пути из проверки.
    """
    
    def __init__(self, app, excluded_paths: List[str] = None, prefix: Optional[str] = None):
        super().__init__(app)
        self.excluded_paths = excluded_paths or [
            "/docs",
            "/openapi.json",
            "/redoc",
            "/auth/login",
            "/auth/refresh",
        ]
        if prefix:
            self.excluded_paths = [prefix + i for i in self.excluded_paths]
    
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        
        # Проверяем, нужно ли пропускать аутентификацию
        if self._is_excluded(path):
            logger.debug("Путь %s исключен из проверки аутентификации", path)
            return await call_next(request)
        
        # Получаем токен из заголовка
        auth_header = request.headers.get("Authorization")
        
        try:
            # Используем общую функцию проверки с require_auth=True
            token_data = verify_token_from_header(auth_header, require_auth=True)
            
            # Добавляем данные в request state
            request.state.employee_id = token_data["employee_id"]
            request.state.token_payload = token_data["payload"]
            request.state.is_authenticated = not token_data["is_anonymous"]
            
        except Exception as exc:
            # verify_token_from_header уже выбросит HTTPException при require_auth=True
            # Но middleware перехватывает все исключения, поэтому возвращаем ошибку вручную
            logger.exception("Ошибка аутентификации в middleware")
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Невалидный или истекший токен"}
            )
        
        return await call_next(request)
    
    def _is_excluded(self, path: str) -> bool:
        """Проверяет, исключен ли путь из проверки аутентификации."""
        normalized_path = path.rstrip("/")
        
        for excluded_path in self.excluded_paths:
            normalized_excluded = excluded_path.rstrip("/")
            
            if normalized_path == normalized_excluded:
                return True
            if normalized_path.startswith(normalized_excluded + "/"):
                return True
            # Для системных путей проверяем наличие в конце
            if normalized_excluded in ["/docs", "/redoc", "/openapi.json"]:
                if normalized_path.endswith(normalized_excluded):
                    return True
        return False