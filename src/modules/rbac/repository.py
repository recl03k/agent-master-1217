"""rbac 子包仓储层：RBAC 域聚合读取（不写库、不新增表）。"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.permission.model import Permission
from src.modules.role.model import Role, role_permissions
from src.modules.user.model import User, user_roles


class RbacRepository:
    """RBAC 域查询：当前用户的权限码聚合。

    只读仓储——RBAC 写操作（建角色/授权）仍走 role/permission 模块既有接口。
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_user(self, user_id: int) -> User | None:
        """按 id 查用户（roles 经 lazy='selectin' 立即加载）。"""
        return await self.db.get(User, user_id)

    async def get_user_role_ids(self, user_id: int) -> list[int]:
        """用户挂的角色 id 列表。"""
        result = await self.db.execute(
            select(user_roles.c.role_id).where(user_roles.c.user_id == user_id)
        )
        return list(result.scalars())

    async def get_user_permission_codes(self, user_id: int) -> set[str]:
        """用户经角色聚合出的全部权限码（去重）。

        一条 JOIN 查询：user_roles -> roles -> role_permissions -> permissions。
        superuser 语义不进这里——判定层（service）短路处理。
        """
        stmt = (
            select(Permission.code)
            .select_from(role_permissions)
            .join(Role, Role.id == role_permissions.c.role_id)
            .join(user_roles, user_roles.c.role_id == Role.id)
            .join(Permission, Permission.id == role_permissions.c.permission_id)
            .where(user_roles.c.user_id == user_id)
        )
        result = await self.db.execute(stmt)
        return set(result.scalars())
