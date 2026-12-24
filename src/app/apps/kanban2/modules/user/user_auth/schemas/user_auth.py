from pydantic import BaseModel

class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    
    
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Запрос на внешнюю авторизацию в GPS-системе."""
    username: str = Field(..., description="Логин сотрудника (например, '014942')")
    password: str = Field(..., description="Пароль (в открытом виде или уже зашифрованный)")
    password_encrypted: bool = Field(
        True,
        description="True — password уже зашифрован; False — зашифровать на бэкенде",
    )


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., examples=["eyJhbGciOiJIUzI1NiIs..."])


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"