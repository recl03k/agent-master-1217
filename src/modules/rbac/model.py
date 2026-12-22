"""RBAC 域实体归集。

本包不新增表：users/roles/permissions 三张实体表由
src/modules/{user,role,permission}/model.py 定义（数据库设计报告定稿），
user_roles/role_permissions 为纯关联表（复合主键，无业务属性）。
此处仅 re-export，使 rbac 子包内引用单一入口。
"""
from src.modules.user.model import User, user_roles
from src.modules.role.model import Role, role_permissions
from src.modules.permission.model import Permission

__all__ = ["User", "Role", "Permission", "user_roles", "role_permissions"]
