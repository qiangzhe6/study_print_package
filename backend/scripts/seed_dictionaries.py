"""Repeatable seed for roles, permissions, subjects, grades and role bindings."""
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.models import Role, Permission, RolePermission, Subject, Grade


def seed() -> None:
    db: Session = SessionLocal()
    try:
        for code, name in [("super_admin", "系统管理员"), ("content_admin", "内容管理员"), ("readonly_ops", "只读运营")]:
            if not db.query(Role).filter_by(role_code=code).first():
                db.add(Role(role_code=code, role_name=name))
        db.flush()

        permissions = {
            "dashboard.read": "查看数据概览", "content.read": "查看资料", "content.write": "新增和编辑资料",
            "content.review": "审核资料", "content.publish": "发布和下架资料", "imports.manage": "管理导入任务",
            "users.read": "查看最小化用户信息", "settings.manage": "管理系统配置",
            "admins.manage": "管理后台账号和角色", "audit.read": "查看操作日志",
        }
        permission_rows = {}
        for code, description in permissions.items():
            row = db.query(Permission).filter_by(permission_code=code).first()
            if not row:
                row = Permission(permission_code=code, description=description)
                db.add(row)
                db.flush()
            permission_rows[code] = row

        super_role = db.query(Role).filter_by(role_code="super_admin").one()
        content_role = db.query(Role).filter_by(role_code="content_admin").one()
        readonly_role = db.query(Role).filter_by(role_code="readonly_ops").one()
        bindings = {
            super_role.id: list(permission_rows.values()),
            content_role.id: [permission_rows[x] for x in ("dashboard.read", "content.read", "content.write", "content.review", "content.publish", "imports.manage")],
            readonly_role.id: [permission_rows["dashboard.read"], permission_rows["content.read"], permission_rows["audit.read"]],
        }
        for role_id, rows in bindings.items():
            for permission in rows:
                exists = db.query(RolePermission).filter_by(role_id=role_id, permission_id=permission.id).first()
                if not exists:
                    db.add(RolePermission(role_id=role_id, permission_id=permission.id))

        for code, name, sort in [("math", "数学", 1), ("chinese", "语文", 2), ("english", "英语", 3)]:
            if not db.query(Subject).filter_by(code=code).first():
                db.add(Subject(code=code, name=name, sort_order=sort))
        for number, name in [(n, f"{n}年级") for n in range(1, 7)]:
            if not db.query(Grade).filter_by(grade_number=number).first():
                db.add(Grade(grade_number=number, display_name=name))
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
