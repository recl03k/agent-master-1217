"""rbac 子包测试：服务层判定语义 + API 级接口。

服务层用例对照 core/deps.py:require_permission 的判定顺序：
superuser 短路 → 精确命中 → 模块通配 → 不命中。
API 级用例走 conftest 的 client（ASGITransport，get_db 覆盖为临时库）。
"""
import pytest
from sqlalchemy import insert as sa_insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.permission.model import Permission
from src.modules.rbac.repository import RbacRepository
from src.modules.rbac.service import RbacService
from src.modules.role.model import Role, role_permissions
from src.modules.user.model import User, user_roles


def _service(db: AsyncSession) -> RbacService:
    return RbacService(db)


# ---------------------------------------------------------------- 服务层


@pytest.mark.asyncio(loop_scope="session")
async def test_service_check_superuser_short_circuit(seed):
    """admin（is_superuser=True）判任何码 → allowed=True, via='superuser'。"""
    async with seed["session_factory"]() as db:
        user = await RbacRepository(db).get_user(1)
        assert user is not None and user.is_superuser
        result = await _service(db).check(user, "agent:delete")
        assert result.allowed is True
        assert result.via == "superuser"


@pytest.mark.asyncio(loop_scope="session")
async def test_service_check_exact_hit(seed):
    """operator 持 user:list → 精确命中。"""
    async with seed["session_factory"]() as db:
        user = await RbacRepository(db).get_user(2)
        result = await _service(db).check(user, "user:list")
        assert result.allowed is True
        assert result.via == "exact"


@pytest.mark.asyncio(loop_scope="session")
async def test_service_check_missing(seed):
    """operator 不持 user:create → allowed=False, via='none'。"""
    async with seed["session_factory"]() as db:
        user = await RbacRepository(db).get_user(2)
        result = await _service(db).check(user, "user:create")
        assert result.allowed is False
        assert result.via == "none"


@pytest.mark.asyncio(loop_scope="session")
async def test_service_check_writer_role_exact(seed):
    """writer（editor 角色，仅持 user:update）→ 非 superuser 精确命中 200 语义。"""
    async with seed["session_factory"]() as db:
        user = await RbacRepository(db).get_user(5)
        result = await _service(db).check(user, "user:update")
        assert result.allowed is True
        assert result.via == "exact"


@pytest.mark.asyncio(loop_scope="session")
async def test_service_check_wildcard_hit_and_module_boundary(seed):
    """动态造 wildcard 用户（角色持 prompt:*）：命中 prompt:delete 通配；不跨模块命中 model:list。"""
    async with seed["session_factory"]() as db:
        await _ensure_wildcard_fixture(db)
        user = await RbacRepository(db).get_user(6)
        svc = _service(db)
        hit = await svc.check(user, "prompt:delete")
        assert hit.allowed is True
        assert hit.via == "wildcard:prompt:*"
        boundary = await svc.check(user, "model:list")
        assert boundary.allowed is False
        assert boundary.via == "none"


@pytest.mark.asyncio(loop_scope="session")
async def test_service_wildcard_setup_idempotent(seed):
    """重入幂等：_ensure_wildcard_fixture 在同一 session 连调两次不冲突，判定结果一致。"""
    async with seed["session_factory"]() as db:
        await _ensure_wildcard_fixture(db)
        await _ensure_wildcard_fixture(db)
        user = await RbacRepository(db).get_user(6)
        result = await _service(db).check(user, "prompt:delete")
        assert result.allowed is True
        assert result.via == "wildcard:prompt:*"


async def _ensure_wildcard_fixture(db: AsyncSession) -> None:
    """动态造 wildcard 用户/角色（幂等：已存在则复用）。"""
    wild_role = await db.scalar(select(Role).where(Role.code == "wildcard-test"))
    if wild_role is None:
        wild_role = Role(code="wildcard-test", name="通配演示角色")
        db.add(wild_role)
        await db.flush()
    wild_perm = await db.scalar(select(Permission).where(Permission.code == "prompt:*"))
    assert wild_perm is not None
    link = await db.scalar(
        select(role_permissions.c.role_id).where(
            role_permissions.c.role_id == wild_role.id,
            role_permissions.c.permission_id == wild_perm.id,
        )
    )
    if link is None:
        await db.execute(sa_insert(role_permissions).values(role_id=wild_role.id, permission_id=wild_perm.id))
    wild_user = await db.scalar(select(User).where(User.username == "wildcard"))
    if wild_user is None:
        wild_user = User(
            id=6, username="wildcard", email="wildcard@example.com",
            hashed_password="x", is_active=True, is_superuser=False,
        )
        db.add(wild_user)
        await db.flush()
        await db.execute(sa_insert(user_roles).values(user_id=6, role_id=wild_role.id))
    await db.commit()


@pytest.mark.asyncio(loop_scope="session")
async def test_service_mine_operator(seed):
    """operator 聚合：9 个 :list 码 + operator 角色，is_superuser=False。"""
    async with seed["session_factory"]() as db:
        user = await RbacRepository(db).get_user(2)
        mine = await _service(db).mine(user)
        assert mine.is_superuser is False
        assert mine.username == "operator"
        assert sorted(mine.permissions) == sorted([
            "user:list", "role:list", "permission:list", "provider:list", "model:list",
            "prompt:list", "knowledge:list", "tool:list", "agent:list",
        ])
        assert any(r.code == "operator" for r in mine.roles)


@pytest.mark.asyncio(loop_scope="session")
async def test_service_menu_visibility(seed):
    """菜单可见性：operator 9 模块（各持 1 个 :list 码）；zeroperm 0 模块；admin（superuser）全 9 模块。"""
    async with seed["session_factory"]() as db:
        svc = _service(db)
        operator = await RbacRepository(db).get_user(2)
        menu = await svc.menu(operator)
        assert len(menu) == 9
        assert {m.module for m in menu} == {
            "user", "role", "permission", "provider", "model",
            "prompt", "knowledge", "tool", "agent",
        }
        assert all(len(m.permissions) == 1 for m in menu)

        zeroperm = await RbacRepository(db).get_user(3)
        assert await svc.menu(zeroperm) == []

        admin = await RbacRepository(db).get_user(1)
        assert len(await svc.menu(admin)) == 9


# ---------------------------------------------------------------- API 级


@pytest.mark.asyncio(loop_scope="session")
async def test_api_mine_operator(client, auth_headers, seed):
    """operator GET /rbac/mine -> code=200, permissions 长度 9, is_superuser=False。"""
    resp = await client.get(
        "/api/v1/rbac/mine", headers=auth_headers(seed["operator_id"]))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 200
    data = body["data"]
    assert data["is_superuser"] is False
    assert data["username"] == "operator"
    assert len(data["permissions"]) == 9
    assert any(r["code"] == "operator" for r in data["roles"])


@pytest.mark.asyncio(loop_scope="session")
async def test_api_menu_zeroperm_empty(client, auth_headers, seed):
    """zeroperm GET /rbac/mine/menu -> data=[]（0 模块可见）。"""
    resp = await client.get(
        "/api/v1/rbac/mine/menu", headers=auth_headers(seed["zeroperm_id"]))
    body = resp.json()
    assert body["code"] == 200
    assert body["data"] == []


@pytest.mark.asyncio(loop_scope="session")
async def test_api_menu_admin_full(client, auth_headers, seed):
    """admin GET /rbac/mine/menu -> 9 个模块全部可见。"""
    resp = await client.get(
        "/api/v1/rbac/mine/menu", headers=auth_headers(seed["admin_id"]))
    body = resp.json()
    assert body["code"] == 200
    assert len(body["data"]) == 9
    assert {m["module"] for m in body["data"]} == {
        "user", "role", "permission", "provider", "model",
        "prompt", "knowledge", "tool", "agent",
    }


@pytest.mark.asyncio(loop_scope="session")
async def test_api_check_denied_via_none(client, auth_headers, seed):
    """operator GET /rbac/check?code=agent:delete -> allowed=False, via=none。"""
    resp = await client.get(
        "/api/v1/rbac/check",
        params={"code": "agent:delete"},
        headers=auth_headers(seed["operator_id"]),
    )
    body = resp.json()
    assert body["code"] == 200
    assert body["data"] == {"allowed": False, "via": "none"}


@pytest.mark.asyncio(loop_scope="session")
async def test_api_check_superuser_allowed(client, auth_headers, seed):
    """admin GET /rbac/check?code=agent:delete -> allowed=True, via=superuser。"""
    resp = await client.get(
        "/api/v1/rbac/check",
        params={"code": "agent:delete"},
        headers=auth_headers(seed["admin_id"]),
    )
    body = resp.json()
    assert body["code"] == 200
    assert body["data"] == {"allowed": True, "via": "superuser"}


@pytest.mark.asyncio(loop_scope="session")
async def test_api_no_token_401(client):
    """无 token GET /rbac/mine -> HTTP 401（oauth2 auto_error 语义，与 /users/me 一致）。"""
    resp = await client.get("/api/v1/rbac/mine")
    assert resp.status_code == 401


@pytest.mark.asyncio(loop_scope="session")
async def test_api_check_missing_param_422(client, auth_headers, seed):
    """GET /rbac/check 缺 code 参数 -> 422（query 必填）。"""
    resp = await client.get(
        "/api/v1/rbac/check", headers=auth_headers(seed["operator_id"]))
    assert resp.status_code == 422


@pytest.mark.asyncio(loop_scope="session")
async def test_api_check_wildcard_boundary(client, auth_headers, seed):
    """operator 无 tool:* 且无 tool:delete -> via=none（通配命中与模块边界由服务层用例覆盖）。"""
    resp = await client.get(
        "/api/v1/rbac/check",
        params={"code": "tool:delete"},
        headers=auth_headers(seed["operator_id"]),
    )
    body = resp.json()
    assert body["data"] == {"allowed": False, "via": "none"}
