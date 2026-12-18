from datetime import datetime, timedelta, timezone
from typing import Literal
from jose import jwt
from app.core.config import settings


def create_admin_token(admin_id: int, role_code: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(admin_id),
        "role": role_code,
        "iat": int(now.timestamp()),
        "exp": now + timedelta(minutes=settings.admin_token_minutes),
        "type": "admin",
    }
    return jwt.encode(payload, settings.admin_jwt_secret, algorithm="HS256")


def decode_admin_token(token: str) -> dict:
    payload = jwt.decode(token, settings.admin_jwt_secret, algorithms=["HS256"])
    if payload.get("type") != "admin":
        raise ValueError("不是管理员令牌")
    return payload
