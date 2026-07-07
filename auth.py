import time
from functools import wraps

import jwt
from flask import g, request

from config import Config
from errors import ApiError


def generate_token(api_key: str) -> str:
    if not Config.ODOO_API_KEY or api_key != Config.ODOO_API_KEY:
        raise ApiError("INVALID_API_KEY", "API key inválida", status_code=401)

    payload = {
        "sub": "middleware-client",
        "iat": int(time.time()),
        "exp": int(time.time()) + Config.JWT_EXPIRES_IN,
    }
    return jwt.encode(payload, Config.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, Config.JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ApiError("TOKEN_EXPIRED", "El token ha expirado", status_code=401)
    except jwt.InvalidTokenError:
        raise ApiError("INVALID_TOKEN", "Token inválido", status_code=401)


def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise ApiError("MISSING_TOKEN", "Falta el token de autenticación", status_code=401)
        token = auth_header.split(" ", 1)[1]
        g.jwt_payload = decode_token(token)
        return f(*args, **kwargs)

    return wrapper
