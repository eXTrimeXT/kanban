from .....exceptions import ValidationError, NotFoundError, ConflictError, AppError


# ---------- 404 Not Found ----------

class ProjectNotFoundException(NotFoundError):
    """Проект не найден."""
    code = "PROJECT_NOT_FOUND"


# ---------- 400 Validation ----------

class InvalidDateFormatException(ValidationError):
    """Некорректный формат даты. Ожидается ISO-формат (YYYY-MM-DD)."""
    code = "INVALID_DATE_FORMAT"


# ---------- 500 Service ----------

class ProjectBoardCreationFailedException(AppError):
    """Не удалось создать доску для проекта."""
    status_code = 500
    code = "PROJECT_BOARD_CREATION_FAILED"


class ProjectPersistenceException(AppError):
    """Ошибка сохранения проекта в БД."""
    status_code = 500
    code = "PROJECT_PERSISTENCE_ERROR"


class ProjectAttachmentsLoadException(AppError):
    """Не удалось загрузить вложения проекта."""
    status_code = 500
    code = "PROJECT_ATTACHMENTS_LOAD_FAILED"


class ProjectUsersLoadException(AppError):
    """Не удалось загрузить пользователей проекта."""
    status_code = 500
    code = "PROJECT_USERS_LOAD_FAILED"