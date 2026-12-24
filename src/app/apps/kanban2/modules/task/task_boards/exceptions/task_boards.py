# app/modules/task/task_boards/exceptions.py

from .....exceptions import ValidationError, NotFoundError, ConflictError, AppError


# ---------- 404 Not Found ----------

class BoardNotFoundException(NotFoundError):
    """Доска задач не найдена."""
    code = "BOARD_NOT_FOUND"


class BoardUserNotFoundException(NotFoundError):
    """Пользователь доски не найден."""
    code = "BOARD_USER_NOT_FOUND"


class ZupEmployeeNotFoundException(NotFoundError):
    """Сотрудник не найден в системе ZUP."""
    code = "ZUP_EMPLOYEE_NOT_FOUND"


# ---------- 409 Conflict ----------

class BoardAlreadyExistsException(ConflictError):
    """Доска для проекта уже существует."""
    code = "BOARD_ALREADY_EXISTS"


class BoardUserAlreadyExistsException(ConflictError):
    """Пользователь уже добавлен в проект."""
    code = "BOARD_USER_ALREADY_EXISTS"


# ---------- 502 Bad Gateway ----------

class ZupIntegrationException(AppError):
    """Ошибка интеграции с ZUP."""
    status_code = 502
    code = "ZUP_INTEGRATION_ERROR"


# ---------- 500 Service ----------

class BoardPersistenceException(AppError):
    """Ошибка сохранения доски в БД."""
    status_code = 500
    code = "BOARD_PERSISTENCE_ERROR"


class BoardUserPersistenceException(AppError):
    """Ошибка сохранения пользователя доски в БД."""
    status_code = 500
    code = "BOARD_USER_PERSISTENCE_ERROR"