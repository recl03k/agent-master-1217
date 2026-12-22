"""rbac 子包服务层：当前用户的权限聚合与授权判定。

判定语义与 core/deps.py:require_permission 保持一致：
superuser 短路放行 -> 权限码精确命中 -> 模块通配（模块边界，不跨模块）-> 不命中。
"""
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.rbac.repository import RbacRepository
from src.modules.rbac.schema import (
    MODULE_MENUS,
    MenuRead,
    PermissionCheckRead,
    RbacMeRead,
)
from src.modules.role.schema import RoleRead
from src.modules.user.model import User


class RbacService:
    """授权功能：判断登录成功的用户是否对某个操作（权限码）或菜单有操作权限。"""

    def __init__(self, db: AsyncSession) -> None:
        self.repo = RbacRepository(db)
        self.db = db

    async def mine(self, user: User) -> RbacMeRead:
        """当前用户聚合视图：身份 + 角色（RoleRead）+ 去重权限码列表。"""
        codes = await self.repo.get_user_permission_codes(user.id)
        return RbacMeRead(
            user_id=user.id,
            username=user.username,
            is_superuser=bool(user.is_superuser),
            roles=[RoleRead.model_validate(role) for role in user.roles],
            permissions=sorted(codes),
        )

    async def menu(self, user: User) -> list[MenuRead]:
        """当前用户可见模块菜单。

        模块可见条件：持有 `module:*` 或任一 `module:<action>`；
        superuser 直接返回全部 9 个模块（permissions 为其聚合码全集）。
        """
        codes = await self.repo.get_user_permission_codes(user.id)
        menus: list[MenuRead] = []
        for module, name in MODULE_MENUS:
            owned = sorted(c for c in codes if c == f"{module}:*" or c.startswith(f"{module}:"))
            if user.is_superuser or owned:
                menus.append(MenuRead(module=module, name=name, permissions=owned))
        return menus

    async def check(self, user: User, code: str) -> PermissionCheckRead:
        """判定当前用户是否持有权限码 code。

        判定顺序（与 require_permission 一致）：
        1. is_superuser=True -> 放行（via='superuser'）
        2. code 精确命中聚合码 -> 放行（via='exact'）
        3. 聚合码含 `模块:*` 且模块前缀等于 code 前缀 -> 放行（via='wildcard:模块:*'）
        4. 均不命中 -> 拒绝（via='none'）
        """
        if user.is_superuser:
            return PermissionCheckRead(allowed=True, via="superuser")
        codes = await self.repo.get_user_permission_codes(user.id)
        if code in codes:
            return PermissionCheckRead(allowed=True, via="exact")
        wildcard = f"{code.split(':', 1)[0]}:*"
        if wildcard in codes:
            return PermissionCheckRead(allowed=True, via=f"wildcard:{wildcard}")
        return PermissionCheckRead(allowed=False, via="none")
