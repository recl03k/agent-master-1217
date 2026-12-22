"""rbac 子包 Pydantic Schema（VO 层，模块文档中的 value object）。"""
from pydantic import BaseModel

from src.modules.role.schema import RoleRead

# 9 个业务模块的菜单常量（module 前缀 ↔ 中文名），供 /rbac/mine/menu 返回
MODULE_MENUS: list[tuple[str, str]] = [
    ("user", "用户管理"),
    ("role", "角色管理"),
    ("permission", "权限管理"),
    ("provider", "提供商管理"),
    ("model", "模型管理"),
    ("prompt", "提示词管理"),
    ("knowledge", "知识库管理"),
    ("tool", "工具管理"),
    ("agent", "智能体管理"),
]


class RbacMeRead(BaseModel):
    """当前用户聚合视图：身份 + 角色 + 去重后的权限码列表。"""
    user_id: int
    username: str
    is_superuser: bool
    roles: list[RoleRead] = []
    permissions: list[str] = []


class MenuRead(BaseModel):
    """单个可见模块菜单项：模块标识 + 中文名 + 该用户在该模块持有的权限码。"""
    module: str
    name: str
    permissions: list[str] = []


class PermissionCheckRead(BaseModel):
    """权限判定结果：是否允许 + 命中途径（superuser/exact/wildcard:<码>/none）。"""
    allowed: bool
    via: str
