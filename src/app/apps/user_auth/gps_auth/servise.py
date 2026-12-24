import logging
import base64
import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.backends import default_backend
import jwt

from src.core.utils.normalise_employee_id import normalise_employee_id


from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

API_BASE_URL = "http://gps-test.hmmr.ru/api"


"""
external_login - принимает логин и пароль и выдаёт токен
decode_token - дешифрует токен

"""

def get_public_key(session: requests.Session = requests.Session()) -> dict:
    resp = session.get(f"{API_BASE_URL}/user_key")
    resp.raise_for_status()
    return resp.json()

def encrypt_password(password: str, pem_key: Optional[str] = None) -> str:
    if not pem_key:
        pem_key = get_public_key()['key']
    pub_key = serialization.load_pem_public_key(pem_key.encode(), backend=default_backend())
    encrypted = pub_key.encrypt(password.encode("utf-8"), padding.PKCS1v15())
    return base64.b64encode(encrypted).decode("utf-8")


def external_login(username: str, password: str, password_encypted: bool = True) -> str:
    session = requests.Session()
    key = get_public_key(session)
    if not(password_encypted):
        enc_pwd = encrypt_password(password, key['key'])
    else:
        enc_pwd = password
    username = normalise_employee_id(username, 'gw')
    resp = session.post(
        f"{API_BASE_URL}/user_auth",
        json={"login": username, "password": enc_pwd, 'id': key['id']},
        headers={"Content-Type": "application/json"}
    )
    resp.raise_for_status()

    data = resp.json()
    if data.get("status") != "success":
        logger.error(f"Ошибка авторизации: {data.get('msg')}")
        raise RuntimeError(f"Ошибка авторизации: {data.get('msg')}")
    return data["data"]["token"]

JWT_SECRET_KEY = "geasd$#3neGG!#@J#nnd28n"


def decode_token(token: str, secret_key: Optional[str] = None) -> Dict[str, Any]:
    key = secret_key or JWT_SECRET_KEY
    if key:
        payload = jwt.decode(
            token,
            key=key,
            algorithms=["HS256"],
            options={"verify_exp": True}
        )
    else:
        logger.warning(
            "Секретный ключ JWT не настроен. Токен декодирования без проверки подписи! "
            "Установите JWT_SECRET_KEY для работы."
        )
        payload = jwt.decode(
            token,
            options={"verify_signature": False, "verify_exp": True}
        )
    return payload

