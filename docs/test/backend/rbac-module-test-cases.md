# RBAC 模块后端单元测试用例说明

> 模块：`src/modules/rbac/`（授权功能：判断登录成功的用户是否对某操作/菜单有权限）
> 测试文件：`test/test_rbac_module.py`（16 条用例）
> 测试框架：pytest + pytest-asyncio（loop_scope=session）+ httpx ASGITransport
> 夹具：`test/conftest.py`（临时 SQLite + 固定种子：admin=1 superuser / operator=2 持 9 个 :list / zeroperm=3 零权限 / disabled=4 停用 / writer=5 持 user:update）

## 一、判定语义（被测行为）

与 `src/core/deps.py:require_permission` 完全一致的四级判定顺序：

1. `is_superuser=True` → 直接放行（via=`superuser`）
2. 权限码精确命中用户聚合码 → 放行（via=`exact`）
3. 聚合码含 `模块:*` 且模块前缀等于目标码前缀 → 放行（via=`wildcard:模块:*`，模块边界不跨模块）
4. 均不命中 → 拒绝（via=`none`）

## 二、服务层用例（RbacService，直连临时库，8 条）

| 用例 | 输入 | 期望 |
|------|------|------|
| test_service_check_superuser_short_circuit | admin（superuser）check("agent:delete") | allowed=True, via="superuser" |
| test_service_check_exact_hit | operator check("user:list") | allowed=True, via="exact" |
| test_service_check_missing | operator check("user:create") | allowed=False, via="none" |
| test_service_check_writer_role_exact | writer（editor 角色持 user:update）check("user:update") | allowed=True, via="exact"（非超管精确命中） |
| test_service_check_wildcard_hit_and_module_boundary | 动态造用户持 prompt:*：check("prompt:delete") / check("model:list") | 通配命中 via="wildcard:prompt:*"；模块边界拒绝 via="none" |
| test_service_mine_operator | operator mine() | 9 个 :list 码（去重排序）+ operator 角色 + is_superuser=False |
| test_service_menu_visibility | operator / zeroperm / admin 的 menu() | 9 模块（各持 1 码）/ 0 模块 / 9 模块（superuser 全量） |
| test_service_wildcard_setup_idempotent | _ensure_wildcard_fixture 同 session 连调两次 | 无 IntegrityError，判定结果一致（通配码幂等建数） |

## 三、API 级用例（经真实 FastAPI app，8 条）

路由：`/api/v1/rbac/{mine,mine/menu,check}`，守卫 = `Depends(get_current_user)`（仅登录，无权限码校验，与 `GET /users/me` 同语义）。

| 用例 | 输入 | 期望 |
|------|------|------|
| test_api_mine_operator | operator GET /rbac/mine | HTTP 200，body.code=200，data.permissions 长度 9，roles 含 operator |
| test_api_menu_zeroperm_empty | zeroperm GET /rbac/mine/menu | body.code=200，data=[] |
| test_api_menu_admin_full | admin GET /rbac/mine/menu | body.code=200，9 个模块全可见 |
| test_api_check_denied_via_none | operator GET /rbac/check?code=agent:delete | data={"allowed": false, "via": "none"} |
| test_api_check_superuser_allowed | admin GET /rbac/check?code=agent:delete | data={"allowed": true, "via": "superuser"} |
| test_api_no_token_401 | 无 token GET /rbac/mine | HTTP 401（oauth2 auto_error） |
| test_api_check_missing_param_422 | operator GET /rbac/check（无 code） | HTTP 422（query 必填） |
| test_api_check_wildcard_boundary | operator GET /rbac/check?code=tool:delete | data={"allowed": false, "via": "none"} |

## 四、与 rbac-plan 用例表的语义对应

| rbac-plan 用例 | 本模块对应 |
|---|---|
| 5 superuser 放行 | test_service_check_superuser_short_circuit / test_api_check_superuser_allowed |
| 4 有权限 200（非超管精确命中） | test_service_check_writer_role_exact |
| 6 通配命中 | test_service_check_wildcard_hit_and_module_boundary（prompt:* → prompt:delete） |
| 7 通配不跨模块 | 同上（model:list 拒绝） |
| 2/3 缺码 403（接口守卫侧） | 由 `test/test_rbac.py`（接口级鉴权）覆盖；本模块 /check 提供同等语义的查询式判定（via=none） |

## 五、已知基线

全量回归中以下 2 条失败为环境基线，与本模块无关（CLAUDE.md 登记）：

- `test/test_jwt.py::test_my_token`：硬编码 token 已过期
- `test/test_file_uploader.py::test_upload`：需本地 MinIO（:9000）
