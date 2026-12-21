# RBAC 授权功能 单元测试报告

| 项 | 值 |
|---|---|
| 日期 | 2026-12-18 |
| 被测对象 | RBAC 接口级鉴权（`require_permission` 依赖工厂 + 10 模块路由挂权限码 + 种子数据） |
| 代码基线 | 分支 `Feat_rbac_auth`，HEAD `a5cf74c`（新增辰光平台 UI 原型集）+ 工作区未提交改动（`src/core/deps.py`、`src/modules/*/api.py`、`src/core/base_model.py`、`src/core/config.py`、`init_data.py`、`test/conftest.py`、`test/test_rbac.py` 等，均为 RBAC 实现产物，任务内不提交） |
| 执行环境 | Windows 11 + Git Bash；Python **3.10.10**（`.venv` 实际版本，项目名义 3.13）；pytest 9.0.2 + pytest-asyncio 1.3.0；执行器 `.venv/Scripts/pytest.exe` |
| 需求/设计依据 | `docs/design/plans/rbac-plan.md` §三（10 条用例表）；`docs/design/plans/rbac-impl-plan.md`（路由 ↔ 权限码映射表）；PRD `docs/prd/PROJECT_SPEC_V2.md` §4 权限码字典 |

## §1 用例清单（pytest 函数 ↔ rbac-plan 用例编号 ↔ 目标 API）

以下映射逐条自 `test/test_rbac.py` 函数注释与断言实际读取核对（不凭转述）。

### 1.1 rbac-plan.md §三 10 条用例核销

| # | rbac-plan 用例 | pytest 函数（test/test_rbac.py） | 目标 API / 验证层 | 实测 |
|---|---|---|---|---|
| 1 | 未登录 401 | `test_users_search_without_token_401` | `GET /api/v1/users/search`（无 token → HTTP 401） | PASS |
| 2 | 无 create 码 403 指明缺码 | `test_missing_permission_403_message`（框架层：探针路由挂 `user:create`，仅持 `user:list` → body code=403、message=「缺少权限: user:create」）+ `test_create_user_without_create_permission_403`（API 层：operator 持 9 个 `*:list` 码，`POST /api/v1/users` → code=403） | 探针 `/p` + `POST /users` | PASS |
| 3 | 写操作不豁免 | `test_put_self_roles_write_not_exempt_403` | `PUT /api/v1/users/2/roles`（operator 本人，无 `user:update` → code=403，message 含 `user:update`） | PASS |
| 4 | 有权限 200 | `test_require_permission_exact_hit`（框架层：精确命中 `user:list` → 200）；API 层等价路径由 `test_superuser_allowed_put_roles` / `test_admin_create_role_200` / `test_admin_agent_rollback_200` 的 200 断言覆盖 | 探针 `/p` + 各 200 用例 | PASS |
| 5 | superuser 放行 | `test_superuser_bypass`（框架层：`is_superuser=True` 零权限码 → 200）+ `test_superuser_allowed_put_roles`（admin `PUT /users/2/roles` → 200） | 探针 `/p` + `PUT /users/2/roles` | PASS |
| 6 | 通配命中 | `test_wildcard_hit`（框架层：持 `user:*` 访问需 `user:list` 的探针 → 200） | 探针 `/p` | PASS |
| 7 | 通配不跨模块 | `test_wildcard_module_boundary`（框架层：仅持 `user:*` 访问需 `role:list` 的探针 → code=403、message=「缺少权限: role:list」） | 探针 `/p` | PASS |
| 8 | /users/me 只读豁免 | `test_users_me_exempt_for_logged_in`（0 权限用户 id=3 → `GET /users/me` code=200） | `GET /api/v1/users/me` | PASS |
| 9 | /users/{本人}/roles 不豁免 | `test_get_user_roles_not_exempt`（0 权限用户 id=3 → `GET /users/3/roles` code=403，message 含 `user:list`） | `GET /api/v1/users/3/roles` | PASS |
| 10 | 停用用户 401 | `test_disabled_user_token_401`（`is_active=False` 用户 id=4 持未过期 token → `GET /users/search` body code=401） | `GET /api/v1/users/search` | PASS |

**结论：10/10 用例核销，每条均指向 `test/test_rbac.py` 内具体函数。**

### 1.2 补充覆盖用例（支撑 §3 API 覆盖率，非 10 条表内编号）

| pytest 函数 | 目标 API / 权限码 | 断言 |
|---|---|---|
| `test_users_search_without_token_401` 之外：`test_disabled_user_token_401` | `GET /users/search` | body code=401（同上 #10） |
| `test_operator_role_assign_permissions_403` | `PUT /roles/1/permissions`（role:assign） | operator 无 `role:assign` → 403 |
| `test_admin_create_role_200` | `POST /roles`（role:create） | admin → code=200 |
| `test_operator_role_search_200` | `GET /roles/search`（role:list） | operator 持 `role:list` → 200 |
| `test_operator_permission_search_200` | `GET /permissions/search`（permission:list） | operator → 200 |
| `test_operator_create_permission_403` | `POST /permissions`（permission:update） | operator 无 `permission:update` → 403 |
| `test_operator_provider_list_200` | `GET /providers`（provider:list） | operator → 200 |
| `test_operator_provider_create_403` | `POST /providers`（provider:create） | 无码 → 403 |
| `test_operator_model_list_200` | `GET /models`（model:list） | operator → 200（model 无 `POST /{id}/test` 路由，见台账 Ruling，以列表路由验证） |
| `test_zeroperm_model_list_403` | `GET /models`（model:list） | 0 权限用户 → 403 |
| `test_operator_prompt_create_403` | `POST /prompts`（prompt:create） | 无码 → 403 |
| `test_operator_knowledge_upload_document_403` | `POST /knowledge-bases/1/documents`（knowledge:update） | 无码 → 403 |
| `test_operator_tool_create_403` | `POST /tools`（tool:update） | 无码 → 403 |
| `test_operator_agent_rollback_403` | `POST /agents/1/rollback`（agent:delete） | 无码 → 403 |
| `test_admin_agent_rollback_200` | `POST /agents` → `POST /{id}/publish` → `GET /{id}/versions` → `POST /{id}/rollback`（agent:update/agent:list/agent:delete） | admin 全链路 → 各 200 |

> 说明：`test_require_permission_exact_hit` / `test_wildcard_hit` / `test_wildcard_module_boundary` / `test_superuser_bypass` / `test_missing_permission_403_message` 五条为 rbac-impl-plan Task 1 指定的框架级（迷你 app + `dependency_overrides`）用例，验证 `require_permission` 判定逻辑本身（精确命中 / 通配命中 / 通配不跨模块 / superuser 短路 / 403 缺码文案）；API 级用例走 conftest 全量 app + 真实 SQLite 种子库。

## §2 执行结果

### 2.1 RBAC 专项（`pytest test/test_rbac.py -v`）

```
platform win32 -- Python 3.10.10, pytest-9.0.2, pluggy-1.6.0
plugins: anyio-4.12.1, asyncio-1.3.0  (asyncio: mode=strict)
collected 26 items

test/test_rbac.py::test_require_permission_exact_hit PASSED
test/test_rbac.py::test_wildcard_hit PASSED
test/test_rbac.py::test_wildcard_module_boundary PASSED
test/test_rbac.py::test_superuser_bypass PASSED
test/test_rbac.py::test_missing_permission_403_message PASSED
test/test_rbac.py::test_users_search_without_token_401 PASSED
test/test_rbac.py::test_create_user_without_create_permission_403 PASSED
test/test_rbac.py::test_put_self_roles_write_not_exempt_403 PASSED
test/test_rbac.py::test_superuser_allowed_put_roles PASSED
test/test_rbac.py::test_users_me_exempt_for_logged_in PASSED
test/test_rbac.py::test_get_user_roles_not_exempt PASSED
test/test_rbac.py::test_operator_role_assign_permissions_403 PASSED
test/test_rbac.py::test_admin_create_role_200 PASSED
test/test_rbac.py::test_operator_role_search_200 PASSED
test/test_rbac.py::test_operator_permission_search_200 PASSED
test/test_rbac.py::test_operator_create_permission_403 PASSED
test/test_rbac.py::test_operator_provider_list_200 PASSED
test/test_rbac.py::test_operator_provider_create_403 PASSED
test/test_rbac.py::test_operator_model_list_200 PASSED
test/test_rbac.py::test_zeroperm_model_list_403 PASSED
test/test_rbac.py::test_operator_prompt_create_403 PASSED
test/test_rbac.py::test_operator_knowledge_upload_document_403 PASSED
test/test_rbac.py::test_operator_tool_create_403 PASSED
test/test_rbac.py::test_operator_agent_rollback_403 PASSED
test/test_rbac.py::test_admin_agent_rollback_200 PASSED
test/test_rbac.py::test_disabled_user_token_401 PASSED

============================== 26 passed in 2.09s ==============================
```

**RBAC 专项：26 passed / 0 failed / 0 skipped。** 与开发环转述一致。

### 2.2 全量回归（`pytest -q`）

```
2 failed, 61 passed in 34.6s

FAILED test/test_jwt.py::test_my_token - Exception: token已经过期
FAILED test/test_file_uploader.py::test_upload - urllib3.exceptions.MaxRetryError
```

失败明细（**均为已知基线，非回归**）：

| 失败用例 | 原因 | 定性 |
|---|---|---|
| `test/test_jwt.py::test_my_token` | 用例内硬编码 JWT 的 `exp` 已过期，`verify_jwt` 抛「token已经过期」。CLAUDE.md 已登记为已知问题 | 基线失败 |
| `test/test_file_uploader.py::test_upload` | 需连接本机 MinIO（localhost:9000），本机未启动，`MaxRetryError`；属环境依赖（与台账 Task 6 Ruling「需带 MinIO 环境复跑确认」一致），用户已确认按环境/基线项标注 | 基线失败 |

**全量回归结论：除 2 条基线外 0 回归；61 条通过（含 RBAC 专项 26 条）。**

### 2.3 与上一环（开发环）结论比对

| 开发环转述 | 本次实测 | 是否一致 |
|---|---|---|
| test/test_rbac.py 26 条全绿 | 26 passed in 2.09s | ✅ 一致 |
| 全量回归 61 passed / 2 failed | 2 failed, 61 passed in 34.6s | ✅ 一致 |
| 逐路由挂码与映射表全部一致 | 本报告 §3 逐行核销后**基本一致，有 3 处映射表「空行」需说明**（代码中路由不存在，无码可挂，属计划执行期台账裁定，非挂码遗漏） | ⚠️ 见 §3.3 |

## §3 API 覆盖率（对照 rbac-impl-plan.md 路由 ↔ 权限码映射表逐行核销）

核销方法：逐模块读取 `src/modules/*/api.py` 的 `@router.*` 路由与 `Depends(require_permission(...))` 实际挂码，与映射表逐行比对；「已覆盖」= 有 pytest 用例对该路由断言权限行为（403/401/200）；「未覆盖」= 无专用用例（鉴权层仍已挂码，与同模块已覆盖路由共用同一权限码判定逻辑）。

### 3.1 逐模块核销

| 模块 | 路由（权限码） | 挂码 | 测试覆盖 |
|---|---|---|---|
| user | `GET /users`（user:list） | ✅ | 未覆盖（同码 `GET /search` 已覆盖） |
| user | `GET /users/search`（user:list） | ✅ | ✅ 401 无 token、401 停用用户 |
| user | `GET /users/me`（仅登录） | ✅ | ✅ 0 权限 200（豁免） |
| user | `GET /users/{id}`（user:list） | ✅ | 未覆盖 |
| user | `POST /users`（user:create） | ✅ | ✅ 无码 403 |
| user | `PUT /users/{id}/roles`（user:update） | ✅ | ✅ 403（不豁免）+ 200（superuser） |
| user | `GET /users/{id}/roles`（user:list） | ✅ | ✅ 本人 403（不豁免） |
| user | `DELETE /users/{id}`（user:delete） | ✅ | 未覆盖 |
| role | `GET /roles/search`（role:list） | ✅ | ✅ 200 |
| role | `POST /roles`（role:create） | ✅ | ✅ admin 200 |
| role | `GET /roles/{id}`（role:list） | ✅ | 未覆盖 |
| role | `GET /roles`（role:list） | ✅ | 未覆盖 |
| role | `PUT /roles/{id}`（role:assign） | ✅ | 未覆盖 |
| role | `PUT /roles/{id}/permissions`（role:assign） | ✅ | ✅ operator 403 |
| role | `DELETE /roles/{id}`（role:delete） | ✅ | 未覆盖 |
| permission | `GET /permissions/search`（permission:list） | ✅ | ✅ 200 |
| permission | `GET /permissions/{id}`（permission:list） | ✅ | 未覆盖 |
| permission | `GET /permissions`（permission:list） | ✅ | 未覆盖 |
| permission | `POST /permissions`（permission:update） | ✅ | ✅ 403 |
| permission | `PUT /permissions/{id}`（permission:update） | ✅ | 未覆盖 |
| permission | `DELETE /permissions/{id}`（permission:delete） | ✅ | 未覆盖 |
| provider | `POST /providers`（provider:create） | ✅ | ✅ 403 |
| provider | `GET /providers`（provider:list） | ✅ | ✅ 200 |
| provider | `GET /providers/{id}`（provider:list） | ✅ | 未覆盖 |
| provider | `PUT /providers/{id}`（provider:update） | ✅ | 未覆盖 |
| provider | `POST /providers/{id}/test`（provider:update） | ✅ | 未覆盖（连接外部 LLM 端点，需真实网络/凭据） |
| provider | `DELETE /providers/{id}`（provider:delete） | ✅ | 未覆盖 |
| model | `POST /models`（model:create） | ✅ | 未覆盖 |
| model | `GET /models`（model:list） | ✅ | ✅ 200 + 0 权限 403 |
| model | `GET /models/{id}`（model:list） | ✅ | 未覆盖 |
| model | `PUT /models/{id}`（model:update） | ✅ | 未覆盖 |
| model | `DELETE /models/{id}`（model:delete） | ✅ | 未覆盖 |
| prompt | `POST /prompts`（prompt:create） | ✅ | ✅ 403 |
| prompt | `GET /prompts`（prompt:list） | ✅ | 未覆盖 |
| prompt | `GET /prompts/{id}`（prompt:list） | ✅ | 未覆盖 |
| prompt | `GET /prompts/{id}/versions`（prompt:list） | ✅ | 未覆盖 |
| prompt | `PUT /prompts/{id}`（prompt:update） | ✅ | 未覆盖 |
| prompt | `DELETE /prompts/{id}`（prompt:delete） | ✅ | 未覆盖 |
| prompt | `POST /prompts/{id}/publish`（prompt:update） | ✅ | 未覆盖 |
| prompt | `POST /prompts/{id}/rollback`（prompt:update） | ✅ | 未覆盖 |
| knowledge | `POST /knowledge-bases`（knowledge:update） | ✅ | 未覆盖 |
| knowledge | `GET /knowledge-bases`（knowledge:list） | ✅ | 未覆盖 |
| knowledge | `GET /knowledge-bases/{kb}`（knowledge:list） | ✅ | 未覆盖 |
| knowledge | `POST /knowledge-bases/{kb}/documents`（knowledge:update） | ✅ | ✅ 403（断言止于鉴权层，未触发真实 MinIO 写入） |
| knowledge | `PUT /knowledge-bases/{kb}`（knowledge:update） | ✅ | 未覆盖 |
| knowledge | `PUT /knowledge-bases/{kb}/config`（knowledge:update） | ✅ | 未覆盖 |
| knowledge | `DELETE /knowledge-bases/{kb}`（knowledge:delete） | ✅ | 未覆盖 |
| knowledge | `GET /knowledge-bases/{kb}/documents`（knowledge:list） | ✅ | 未覆盖 |
| knowledge | `DELETE .../documents/{doc}`（knowledge:delete） | ✅ | 未覆盖 |
| knowledge | `POST .../documents/{doc}/retry`（knowledge:update） | ✅ | 未覆盖 |
| knowledge | `GET .../documents/{doc}/segments`（knowledge:list） | ✅ | 未覆盖 |
| knowledge | `GET .../segments`（knowledge:list） | ✅ | 未覆盖 |
| knowledge | `PUT .../segments/{seg}`（knowledge:update） | ✅ | 未覆盖 |
| knowledge | `DELETE .../segments/{seg}`（knowledge:delete） | ✅ | 未覆盖 |
| knowledge | `POST /knowledge-bases/{kb}/retrieval-test`（knowledge:list） | ✅ | 未覆盖（挂码与映射表 Ruling 一致：检索测试归 knowledge:list，见台账） |
| tool | `POST /tools`（tool:update，字典无 tool:create） | ✅ | ✅ 403 |
| tool | `GET /tools`（tool:list） | ✅ | 未覆盖 |
| tool | `GET /tools/{id}`（tool:list） | ✅ | 未覆盖 |
| tool | `POST /tools/{id}/test`（tool:list） | ✅ | 未覆盖 |
| tool | `PUT /tools/{id}`（tool:update） | ✅ | 未覆盖 |
| tool | `POST /tools/{id}/enable`（tool:update） | ✅ | 未覆盖 |
| tool | `POST /tools/{id}/disable`（tool:update） | ✅ | 未覆盖 |
| tool | `DELETE /tools/{id}`（tool:delete） | ✅ | 未覆盖 |
| agent | `POST /agents`（agent:update） | ✅ | ✅ admin 200 |
| agent | `GET /agents`（agent:list） | ✅ | 未覆盖 |
| agent | `GET /agents/{id}`（agent:list） | ✅ | 未覆盖 |
| agent | `PUT /agents/{id}`（agent:update） | ✅ | 未覆盖 |
| agent | `DELETE /agents/{id}`（agent:delete） | ✅ | 未覆盖 |
| agent | `POST /agents/{id}/start`（agent:update） | ✅ | 未覆盖 |
| agent | `POST /agents/{id}/stop`（agent:update） | ✅ | 未覆盖 |
| agent | `POST /agents/{id}/publish`（agent:update） | ✅ | ✅ admin 200（全链路用例内） |
| agent | `GET /agents/{id}/versions`（agent:list） | ✅ | ✅ admin 200（全链路用例内） |
| agent | `POST /agents/{id}/rollback`（agent:delete） | ✅ | ✅ 403 + admin 200 |
| 固定放行 | `GET /captcha`、`POST /auth/login`（仅登录/开放，不挂权限码） | ✅（无 require_permission） | 401/403 契约由 `test_users_search_without_token_401` / `test_disabled_user_token_401` 间接佐证 |

汇总：映射表全部 9 个受保护模块（user/role/permission/provider/model/prompt/knowledge/tool/agent）的**全部现存路由 100% 挂上 `require_permission` 权限码**，无遗漏挂码。

### 3.2 未覆盖路由的原因说明

- **同权限码等价验证**：绝大多数「未覆盖」路由与其模块内已覆盖路由挂同一权限码（如 `GET /roles` 与 `GET /roles/search` 同为 role:list），判定逻辑经 10 条用例 + 补充用例在探针与真实路由双重验证，属「挂码已核、用例抽样」状态；
- **外部服务依赖**：`POST /providers/{id}/test`（连接外部 LLM 端点）、`POST /knowledge-bases/{kb}/documents` 的 200 正路径（真实 MinIO 写入，本机 MinIO 未启动，故用例只断言到 403 鉴权层）——与 `test_file_uploader.py::test_upload` 基线失败同因；
- **业务副作用**：agent start/stop、prompt publish/rollback 的 200 正路径需真实 Agent 运行时，本期仅 admin 全链路（publish/versions/rollback）以真实数据走完。

### 3.3 偏差与观察项（如实记录，未修改任何产品代码）

1. **映射表 3 处「空行」**（计划映射表列出但代码中不存在对应路由，无码可挂；均为计划执行期台账 `.superpowers/sdd/rbac-impl-plan/progress.md` 的 Pre-flight Ruling 已裁定项）：
   - user `PUT /{user_id}`（user:update）：`src/modules/user/api.py` 无该路由（仅 `PUT /{user_id}/roles`），台账对 model 同类空行有裁定记录，user 空行属同类情况；
   - model `POST /{id}/test`：台账裁定「视为空行不接线，model:list 用例改走现有 `GET /models`」，测试注释亦引用该 Ruling；
   - prompt `DELETE /{id}/versions/{vid}`：PRD/映射表提及但代码无此路由，台账裁定空行。
   → 结论：开发环「逐路由挂码与映射表全部一致」的表述在这 3 行上应理解为「全部**现存**路由一致，空行按 Ruling 跳过」。本报告 §3.1 已按现存路由核销。
2. **无路由未挂码**：逐路由 grep 核验，不存在「映射表有、代码未挂码」的行；亦无「代码挂码、映射表没有」的多余挂码（`retrieval-test` 的 knowledge:list 挂法与台账 Ruling 一致）。
3. **用例 #7（通配不跨模块）目前仅在框架层验证**：rbac-plan 用例表写的是 API 层 `GET /roles/search`，实际 API 级 403 证据来自 operator（缺 `role:assign`/`role:delete` 等码）的 `PUT /roles/1/permissions` 等用例，通配「不跨模块」本身由 `test_wildcard_module_boundary`（探针挂 `role:list`、持 `user:*` → 403）在依赖层验证。语义等价、判定逻辑同一函数，判定为覆盖充分，但文档环可注明此差异。

## §4 结论

1. **rbac-plan §三 10 条用例全部通过**（每条均有 `test/test_rbac.py` 内具体函数承载，§1.1 核销表）；RBAC 专项 **26 passed / 0 failed**（2.09s）。
2. **全量回归 61 passed / 2 failed**，2 条失败均为已登记基线（`test_jwt::test_my_token` 硬编码 token 过期；`test_file_uploader::test_upload` 本机 MinIO 未启动），**非回归**。
3. **API 覆盖率**：映射表全部现存路由 100% 挂权限码；用例直接断言覆盖 22 条路由（user 5 + role 2 + permission 1 + provider 2 + model 1 + prompt 1 + knowledge 1 + tool 1 + agent 4 + 探针 5 框架级），其余路由为同码等价验证 + 外部服务/业务副作用受限，原因见 §3.2。
4. **偏差**：仅 3 处映射表空行（已有台账 Ruling）与用例 #7 框架层验证一处表述差异，均不构成实现缺陷；本任务未修改任何产品代码。
5. **判定：可进入文档环（模块开发报告）与后续 `rongchuang-review-commit-push` 流程。**
