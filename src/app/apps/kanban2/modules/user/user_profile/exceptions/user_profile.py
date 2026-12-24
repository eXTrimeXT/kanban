# app/apps/kanban2/user/user_profile/exceptions.py

from .....exceptions import NotFoundError, ConflictError, AppError


# ---------- 404 Not Found ----------

class UserProfileNotFoundException(NotFoundError):
    """Профиль пользователя не найден."""
    code = "USER_PROFILE_NOT_FOUND"


class UserAuthNotFoundException(NotFoundError):
    """Данные авторизации пользователя не найдены."""
    code = "USER_AUTH_NOT_FOUND"


class ZupEmployeeNotFoundException(NotFoundError):
    """Сотрудник не найден в системе ZUP."""
    code = "ZUP_EMPLOYEE_NOT_FOUND"


# ---------- 409 Conflict ----------

class UserProfileAlreadyExistsException(ConflictError):
    """Профиль для сотрудника уже существует."""
    code = "USER_PROFILE_ALREADY_EXISTS"


# ---------- 502 Bad Gateway ----------

class ZupIntegrationException(AppError):
    """Ошибка интеграции с ZUP."""
    status_code = 502
    code = "ZUP_INTEGRATION_ERROR"


# ---------- 500 Service ----------

class UserProfilePersistenceException(AppError):
    """Ошибка сохранения профиля пользователя в БД."""
    status_code = 500
    code = "USER_PROFILE_PERSISTENCE_ERROR"


class UserProfileSerializationException(AppError):
    """Ошибка сериализации профиля пользователя в response-модель."""
    status_code = 500
    code = "USER_PROFILE_SERIALIZATION_ERROR"