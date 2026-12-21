"""RBAC 接口级鉴权测试。

用例编号对照 docs/design/plans/rbac-plan.md §三 测试用例表：
#1 未登录 401 / #2 无 create 码 403 / #3 写操作不豁免 / #4 有权限 200 /
#5 superuser 放行 / #6 通配命中 / #7 通配不跨模块 / #8 /users/me 只读豁免 /
#9 /users/{本人}/roles 不豁免 / #10 停用用户 401
"""
import httpx
import pytest
from fastapi import Depends, FastAPI

from src.core.deps import get_current_user, require_permission
from src.core.exceptions import register_exception_handlers
from src.modules.permission.model import Permission
from src.modules.role.model import Role
from src.modules.user.model import User


def _user(codes: list[str], is_superuser: bool = False) -> User:
    perms = [Permission(code=c, name=c) for c in codes]
    roles = [Role(code="test", name="test", permissions=perms)] if codes else []
    return User(
        id=1,
        username="tester",
        email="tester@example.com",
        hashed_password="x",
        is_active=True,
        is_superuser=is_superuser,
        roles=roles,
    )


@pytest.fixture()
def mini_app():
    """每次新建 FastAPI 实例，避免用例间 dependency_overrides 串扰。"""
    def _make(code: str, user: User) -> FastAPI:
        app = FastAPI()
        register_exception_handlers(app)

        @app.get("/p")
        async def probe(current: User = Depends(require_permission(code))):
            return {"code": 200, "message": "success", "data": current.username}

        app.dependency_overrides[get_current_user] = lambda: user
        return app

    return _make


async def _call(app: FastAPI) -> dict:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get("/p")
    assert resp.status_code == 200
    return resp.json()


@pytest.mark.asyncio
async def test_require_permission_exact_hit(mini_app):  # 用例 #4 有权限 200
    body = await _call(mini_app("user:list", _user(["user:list"])))
    assert body["code"] == 200


@pytest.mark.asyncio
async def test_wildcard_hit(mini_app):  # 用例 #6 通配命中
    body = await _call(mini_app("user:list", _user(["user:*"])))
    assert body["code"] == 200


@pytest.mark.asyncio
async def test_wildcard_module_boundary(mini_app):  # 用例 #7 通配不跨模块
    body = await _call(mini_app("role:list", _user(["user:*"])))
    assert body["code"] == 403
    assert body["message"] == "缺少权限: role:list"


@pytest.mark.asyncio
async def test_superuser_bypass(mini_app):  # 用例 #5 superuser 放行
    body = await _call(mini_app("user:create", _user([], is_superuser=True)))
    assert body["code"] == 200


@pytest.mark.asyncio
async def test_missing_permission_403_message(mini_app):  # 用例 #2 无权限码 403 指明缺码
    body = await _call(mini_app("user:create", _user(["user:list"])))
    assert body["code"] == 403
    assert body["message"] == "缺少权限: user:create"


# ==================== API 级用例（T2：user 模块） ====================

@pytest.mark.asyncio(loop_scope="session")
async def test_users_search_without_token_401(client):  # 用例 #1 未登录 401
    resp = await client.get("/api/v1/users/search")
    assert resp.status_code == 401


@pytest.mark.asyncio(loop_scope="session")
async def test_create_user_without_create_permission_403(client, auth_headers):  # 用例 #2 无 create 码 403
    resp = await client.post(
        "/api/v1/users",
        headers=auth_headers(2),
        json={"username": "newbie", "email": "newbie@example.com", "password": "123456"},
    )
    body = resp.json()
    assert body["code"] == 403
    assert body["message"] == "缺少权限: user:create"


@pytest.mark.asyncio(loop_scope="session")
async def test_put_self_roles_write_not_exempt_403(client, auth_headers):  # 用例 #3 写操作不豁免
    resp = await client.put(
        "/api/v1/users/2/roles", headers=auth_headers(2), json={"role_ids": [1]}
    )
    body = resp.json()
    assert body["code"] == 403
    assert "user:update" in body["message"]


@pytest.mark.asyncio(loop_scope="session")
async def test_superuser_allowed_put_roles(client, auth_headers):  # 用例 #5 superuser 放行
    resp = await client.put(
        "/api/v1/users/2/roles", headers=auth_headers(1), json={"role_ids": [2]}
    )
    body = resp.json()
    assert body["code"] == 200


@pytest.mark.asyncio(loop_scope="session")
async def test_users_me_exempt_for_logged_in(client, auth_headers):  # 用例 #8 /users/me 只读豁免
    resp = await client.get("/api/v1/users/me", headers=auth_headers(3))
    body = resp.json()
    assert body["code"] == 200


@pytest.mark.asyncio(loop_scope="session")
async def test_get_user_roles_not_exempt(client, auth_headers):  # 用例 #9 /users/{本人}/roles 不豁免
    resp = await client.get("/api/v1/users/3/roles", headers=auth_headers(3))
    body = resp.json()
    assert body["code"] == 403
    assert "user:list" in body["message"]


# ==================== API 级用例（T3：role / permission 模块） ====================

@pytest.mark.asyncio(loop_scope="session")
async def test_operator_role_assign_permissions_403(client, auth_headers):
    resp = await client.put(
        "/api/v1/roles/1/permissions", headers=auth_headers(2), json={"permission_ids": []}
    )
    body = resp.json()
    assert body["code"] == 403
    assert "role:assign" in body["message"]


@pytest.mark.asyncio(loop_scope="session")
async def test_admin_create_role_200(client, auth_headers):
    resp = await client.post(
        "/api/v1/roles", headers=auth_headers(1),
        json={"code": "tester_role", "name": "测试角色"},
    )
    body = resp.json()
    assert body["code"] == 200


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_role_search_200(client, auth_headers):
    resp = await client.get("/api/v1/roles/search", headers=auth_headers(2))
    body = resp.json()
    assert body["code"] == 200


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_permission_search_200(client, auth_headers):
    resp = await client.get("/api/v1/permissions/search", headers=auth_headers(2))
    body = resp.json()
    assert body["code"] == 200


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_create_permission_403(client, auth_headers):
    resp = await client.post(
        "/api/v1/permissions", headers=auth_headers(2),
        json={"code": "test:perm", "name": "测试权限"},
    )
    body = resp.json()
    assert body["code"] == 403
    assert "permission:update" in body["message"]


# ==================== API 级用例（T4：provider/model/prompt/knowledge/tool/agent + 停用用户） ====================

@pytest.mark.asyncio(loop_scope="session")
async def test_operator_provider_list_200(client, auth_headers):
    resp = await client.get("/api/v1/providers", headers=auth_headers(2))
    assert resp.json()["code"] == 200


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_provider_create_403(client, auth_headers):
    resp = await client.post(
        "/api/v1/providers", headers=auth_headers(2),
        json={"name": "p", "type": "openai", "endpoint": "http://x"},
    )
    body = resp.json()
    assert body["code"] == 403
    assert "provider:create" in body["message"]


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_model_list_200(client, auth_headers):
    # model 路由无 /test 子路由（见台账 Ruling），以 GET /models 验证 model:list
    resp = await client.get("/api/v1/models", headers=auth_headers(2))
    assert resp.json()["code"] == 200


@pytest.mark.asyncio(loop_scope="session")
async def test_zeroperm_model_list_403(client, auth_headers):
    resp = await client.get("/api/v1/models", headers=auth_headers(3))
    body = resp.json()
    assert body["code"] == 403
    assert "model:list" in body["message"]


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_prompt_create_403(client, auth_headers):
    resp = await client.post(
        "/api/v1/prompts", headers=auth_headers(2),
        json={"name": "p", "content": "hello"},
    )
    body = resp.json()
    assert body["code"] == 403
    assert "prompt:create" in body["message"]


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_knowledge_upload_document_403(client, auth_headers):
    resp = await client.post(
        "/api/v1/knowledge-bases/1/documents", headers=auth_headers(2),
        files={"file": ("a.txt", b"hello", "text/plain")},
    )
    body = resp.json()
    assert body["code"] == 403
    assert "knowledge:update" in body["message"]


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_tool_create_403(client, auth_headers):
    resp = await client.post(
        "/api/v1/tools", headers=auth_headers(2),
        json={"name": "t", "type": "builtin"},
    )
    body = resp.json()
    assert body["code"] == 403
    assert "tool:update" in body["message"]


@pytest.mark.asyncio(loop_scope="session")
async def test_operator_agent_rollback_403(client, auth_headers):
    resp = await client.post(
        "/api/v1/agents/1/rollback", headers=auth_headers(2), json={"version_id": 1}
    )
    body = resp.json()
    assert body["code"] == 403
    assert "agent:delete" in body["message"]


@pytest.mark.asyncio(loop_scope="session")
async def test_admin_agent_rollback_200(client, auth_headers):
    h = auth_headers(1)
    created = (await client.post(
        "/api/v1/agents", headers=h, json={"name": "rbac-agent", "type": "conversation"}
    )).json()
    assert created["code"] == 200
    agent_id = created["data"]["id"]
    published = (await client.post(
        f"/api/v1/agents/{agent_id}/publish", headers=h, json={"changelog": "v"}
    )).json()
    assert published["code"] == 200
    versions = (await client.get(f"/api/v1/agents/{agent_id}/versions", headers=h)).json()
    version_id = versions["data"][0]["id"]
    rolled = (await client.post(
        f"/api/v1/agents/{agent_id}/rollback", headers=h, json={"version_id": version_id}
    )).json()
    assert rolled["code"] == 200


@pytest.mark.asyncio(loop_scope="session")
async def test_disabled_user_token_401(client, auth_headers):  # 用例 #10 停用用户 401
    resp = await client.get("/api/v1/users/search", headers=auth_headers(4))
    body = resp.json()
    assert body["code"] == 401


# ==================== 审查修复：用例 #4 严格化（非超经角色精确命中 200） ====================

@pytest.mark.asyncio(loop_scope="session")
async def test_writer_role_hit_put_roles_200(client, auth_headers):  # 用例 #4（严格化）
    # 非超管 writer(id=5) 经 editor 角色精确持有 user:update → PUT /users/2/roles 200
    resp = await client.put(
        "/api/v1/users/2/roles", headers=auth_headers(5), json={"role_ids": [2]}
    )
    body = resp.json()
    assert body["code"] == 200
