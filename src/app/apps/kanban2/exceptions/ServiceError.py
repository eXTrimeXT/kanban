# app/core/exceptions/ServiceError.py

from .AppError import AppError


class ServiceError(AppError):
    """Серверная ошибка (5xx)."""
    status_code = 500
    code = "ServiceError"