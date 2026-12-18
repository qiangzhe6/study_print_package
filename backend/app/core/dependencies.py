from fastapi import Depends, Header, HTTPException

from app.core.security import decode_admin_token


async def require_admin(authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录")
    try:
        payload = decode_admin_token(authorization.removeprefix("Bearer ").strip())
    except Exception:
        raise HTTPException(status_code=401, detail="令牌无效或已过期")
    return payload


def require_permission(permission: str):
    async def dependency(admin: dict = Depends(require_admin)):
        role = admin.get("role")
        if role not in ("super_admin", "content_admin"):
            raise HTTPException(status_code=403, detail="无权限")
        if role == "content_admin" and permission not in {
            "content.read", "content.write", "content.review", "content.publish", "imports.manage", "dashboard.read"
        }:
            raise HTTPException(status_code=403, detail="无权限")
        return admin
    return Depends(dependency)
