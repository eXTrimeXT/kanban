# app/apps/kanban2/user/user_auth/exceptions.py

from .....exceptions import ValidationError, NotFoundError, AppError


# ---------- 401 Unauthorized ----------

class UnauthorizedError(AppError):
    """Требуется аутентификация."""
    status_code = 401
    code = "UnauthorizedError"


class InvalidGpsTokenException(UnauthorizedError):
    """GPS-токен невалиден или не декодируется."""
    code = "INVALID_GPS_TOKEN"


class EmptyGpsTokenPayloadException(UnauthorizedError):
    """GPS-токен содержит пустой payload."""
    code = "EMPTY_GPS_TOKEN_PAYLOAD"


class GpsTokenMissingLoginException(UnauthorizedError):
    """В GPS-токене отсутствует login."""
    code = "GPS_TOKEN_MISSING_LOGIN"


class EmployeeIdMismatchException(UnauthorizedError):
    """employee_id из запроса не совпадает с login из GPS-токена."""
    code = "EMPLOYEE_ID_MISMATCH"


class InvalidRefreshTokenException(UnauthorizedError):
    """Refresh-токен невалиден или истёк."""
    code = "INVALID_REFRESH_TOKEN"


class InvalidTokenTypeException(UnauthorizedError):
    """Токен не является refresh-токеном."""
    code = "INVALID_TOKEN_TYPE"


class InvalidTokenPayloadException(UnauthorizedError):
    """В payload токена отсутствует sub."""
    code = "INVALID_TOKEN_PAYLOAD"


class UserNotFoundOrDeactivatedException(UnauthorizedError):
    """Пользователь не существует или деактивирован."""
    code = "USER_NOT_FOUND_OR_DEACTIVATED"


# ---------- 403 Forbidden ----------

class ForbiddenError(AppError):
    """Доступ запрещён."""
    status_code = 403
    code = "ForbiddenError"


class UserDeactivatedException(ForbiddenError):
    """Пользователь деактивирован."""
    code = "USER_DEACTIVATED"


# ---------- 400 Validation ----------

class RefreshTokenRequiredException(ValidationError):
    """Refresh-токен обязателен."""
    code = "REFRESH_TOKEN_REQUIRED"


# ---------- 500 Service ----------

class TokenGenerationException(AppError):
    """Ошибка генерации JWT-токенов."""
    status_code = 500
    code = "TOKEN_GENERATION_ERROR"