from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Запрос на внешнюю авторизацию в GPS-системе."""
    username: str = Field(..., description="Логин сотрудника (например, '014942')")
    password: str = Field(..., description="Пароль (в открытом виде или уже зашифрованный)")
    password_encrypted: bool = Field(
        False,
        description="True — password уже зашифрован; False — зашифровать на бэкенде",
    )


class TokenResponse(BaseModel):
    """Ответ с JWT-токеном."""
    token: str = Field(..., description="JWT-токен внешней системы")
    token_type: str = Field("bearer", description="Тип токена")


class DecodeRequest(BaseModel):
    """Запрос на декодирование токена."""
    token: str = Field(..., description="JWT-токен для декодирования")
    secret_key: Optional[str] = Field(
        None, description="Переопределить секретный ключ (по умолчанию — из настроек)"
    )


class DecodeResponse(BaseModel):
    """Декодированное содержимое токена."""
    payload: Dict[str, Any] = Field(..., description="Полезная нагрузка токена")


class PublicKeyResponse(BaseModel):
    """Публичный ключ внешней системы."""
    id: str
    key: str

class EncryptPasswordRequest(BaseModel):
    password: str
    pem_key: Optional[str] = None