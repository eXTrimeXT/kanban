class AppError(Exception):
    """Базовое исключение для всех бизнес-ошибок."""
    status_code: int = 500
    code: str = "INTERNAL_ERROR"

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)