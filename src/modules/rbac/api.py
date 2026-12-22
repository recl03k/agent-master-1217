"""RBAC 授权接口：当前用户的权限聚合、菜单可见性与权限码判定。

路由前缀 /rbac，挂载于 /api/v1 之下。守卫语义：仅需登录（get_current_user），
授权查询服务本身不做权限码校验（登录用户查询"我有什么权限"为自身资源豁免，
与 GET /users/me 同语义）。
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.base_schema import ResponseSchema
from src.core.deps import get_current_user
from src.infra.database import get_db
from src.modules.rbac.schema import MenuRead, PermissionCheckRead, RbacMeRead
from src.modules.rbac.service import RbacService
from src.modules.user.model import User

router = APIRouter(prefix="/rbac", tags=["RBAC授权"])


def get_rbac_service(db: AsyncSession = Depends(get_db)) -> RbacService:
    return RbacService(db)


# GET /api/v1/rbac/mine 当前用户权限聚合（角色 + 去重权限码）
@router.get("/mine", response_model=ResponseSchema[RbacMeRead], summary="当前用户权限聚合",
            dependencies=[Depends(get_current_user)])
async def my_permissions(user: User = Depends(get_current_user),
                         svc: RbacService = Depends(get_rbac_service)) -> ResponseSchema[RbacMeRead]:
    """登录成功用户的权限聚合：user_id / username / is_superuser / roles / permissions（去重排序）。"""
    data = await svc.mine(user)
    return ResponseSchema(data=data)


# GET /api/v1/rbac/mine/menu 当前用户可见模块菜单
@router.get("/mine/menu", response_model=ResponseSchema[list[MenuRead]], summary="当前用户可见模块菜单",
            dependencies=[Depends(get_current_user)])
async def my_menus(user: User = Depends(get_current_user),
                   svc: RbacService = Depends(get_rbac_service)) -> ResponseSchema[list[MenuRead]]:
    """按 9 个业务模块返回可见菜单项；模块可见条件：持有 模块:* 或任一 模块:<动作>；superuser 全量。"""
    data = await svc.menu(user)
    return ResponseSchema(data=data)


# GET /api/v1/rbac/check?code=<权限码> 判定当前用户是否持有该权限码
@router.get("/check", response_model=ResponseSchema[PermissionCheckRead], summary="判定当前用户是否持有指定权限码",
            dependencies=[Depends(get_current_user)])
async def check_permission(code: str = Query(..., description="权限码，如 user:create 或 prompt:delete"),
                           user: User = Depends(get_current_user),
                           svc: RbacService = Depends(get_rbac_service)) -> ResponseSchema[PermissionCheckRead]:
    """判定登录用户对某操作是否有权限；via 说明命中途径（superuser/exact/wildcard:<码>/none）。"""
    data = await svc.check(user, code)
    return ResponseSchema(data=data)
