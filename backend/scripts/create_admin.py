"""Create a back-office account without accepting a password on the command line."""
import argparse
import getpass
import re

from sqlalchemy.exc import IntegrityError

from app.core.password import hash_password
from app.db import SessionLocal
from app.models.models import Admin, Role

_USERNAME = re.compile(r"^[A-Za-z0-9._-]{3,80}$")
_ALLOWED_ROLES = {"super_admin", "content_admin", "readonly_ops"}


def provision_admin(db, username: str, password: str, role_code: str) -> Admin:
    username = username.strip()
    if not _USERNAME.fullmatch(username):
        raise ValueError("用户名须为 3-80 位字母、数字、点、下划线或连字符")
    if len(password) < 12 or len(password) > 128:
        raise ValueError("密码长度必须为 12-128 位")
    if password.casefold() == username.casefold():
        raise ValueError("密码不能与用户名相同")
    if role_code not in _ALLOWED_ROLES:
        raise ValueError("角色无效，请先初始化字典")
    if db.query(Admin).filter_by(username=username).first():
        raise ValueError("该管理员用户名已存在")
    role = db.query(Role).filter_by(role_code=role_code).first()
    if role is None:
        raise ValueError("角色不存在，请先运行字典初始化脚本")
    admin = Admin(
        username=username,
        password_hash=hash_password(password),
        role_id=role.id,
        status="active",
    )
    db.add(admin)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("创建失败：用户名已存在或角色发生变更") from exc
    return admin


def main() -> None:
    parser = argparse.ArgumentParser(description="安全创建一个后台管理员账号")
    parser.add_argument("--username", required=True, help="管理员登录名")
    parser.add_argument("--role", choices=sorted(_ALLOWED_ROLES), default="content_admin")
    args = parser.parse_args()

    password = getpass.getpass("管理员密码（至少 12 位）: ")
    confirmation = getpass.getpass("再次输入密码: ")
    if password != confirmation:
        raise SystemExit("两次输入的密码不一致")

    db = SessionLocal()
    try:
        admin = provision_admin(db, args.username, password, args.role)
        print(f"管理员已创建：{admin.username}（角色：{args.role}）")
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    finally:
        db.close()


if __name__ == "__main__":
    main()
