import logging
from fastapi import APIRouter, HTTPException, status

from . import servise as gps_auth
from .schemas import (
    LoginRequest,
    TokenResponse,
    DecodeRequest,
    DecodeResponse,
    PublicKeyResponse,
    EncryptPasswordRequest
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get(
    "/public-key",
    response_model=PublicKeyResponse,
    summary="Получить публичный ключ GPS-системы",
)
def get_public_key() -> PublicKeyResponse:
    """Возвращает публичный ключ и его id для шифрования пароля."""
    try:
        data = gps_auth.get_public_key()
    except Exception as exc:
        logger.exception("Не удалось получить публичный ключ")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка внешней системы: {exc}",
        )
    return PublicKeyResponse(**data)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Авторизация во внешней GPS-системе",
)
def login(payload: LoginRequest) -> TokenResponse:
    """
    Выполняет внешнюю авторизацию и возвращает JWT-токен.

    - `password_encrypted=True` — пароль уже зашифрован на клиенте.
    - `password_encrypted=False` — пароль в открытом виде, шифруется на бэкенде.
    """
    try:
        token = gps_auth.external_login(
            username=payload.username,
            password=payload.password,
            password_encypted=payload.password_encrypted,
        )
    except RuntimeError as exc:
        # Ошибка авторизации (неверный логин/пароль и т.п.)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Ошибка при внешней авторизации")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Ошибка внешней системы: {exc}",
        )
    return TokenResponse(token=token)


@router.post(
    "/decode",
    response_model=DecodeResponse,
    summary="Декодировать JWT-токен",
)
def decode(payload: DecodeRequest) -> DecodeResponse:
    """
    Декодирует JWT-токен. Если `secret_key` не передан — используется ключ из настроек.
    """
    try:
        decoded = gps_auth.decode_token(payload.token, payload.secret_key)
    except Exception as exc:
        # jwt.DecodeError, jwt.ExpiredSignatureError и т.п.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Не удалось декодировать токен: {exc}",
        )
    return DecodeResponse(payload=decoded)

@router.post(
    "/encrypt_password",
    response_model=str,
    summary="Зашифровать пароль",
)
def encrypt_password(payload: EncryptPasswordRequest) -> DecodeResponse:
    """
    Шифрует пароль по личному коду.
    """
    try:
        decoded = gps_auth.encrypt_password(password=payload.password, pem_key=payload.pem_key)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Не удалось декодировать токен: {exc}",
        )
    return decoded