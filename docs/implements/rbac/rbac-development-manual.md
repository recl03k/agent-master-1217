# RBAC 授权模块（src/modules/rbac）开发手册

> 辰光 Agent 平台 v4 · 后端模块开发文档
> 分支：`Feat_rbac_module` · 交付基线：commit dceba33（RBAC 接口级鉴权实现合并后）
> 配套文档：接口级鉴权规格 `docs/design/plans/rbac-plan.md` §三；数据库设计 `docs/design/db/数据库设计报告.md`；测试文档 `docs/test/backend/rbac-module-test-cases.md` / `rbac-module-test-report.md`

## 1. 模块定位

本模块实现 RBAC 的**授权功能**：判断登录成功的用户是否对某个操作（权限码）或菜单有操作权限。

平台鉴权分两侧，职责不同、语义一致：

| 侧 | 位置 | 作用 |
|---|---|---|
| 守卫侧（接口强控） | `src/core/deps.py:require_permission(code)` | 路由级 `Depends` 工厂：每个受保护接口按权限码拒绝（403 契约） |
| 查询侧（本模块） | `src/modules/rbac/` | 登录用户主动查询"我有哪些权限 / 哪些菜单可见 / 某操作我能不能做" |

本模块**只读、不写**：RBAC 数据模型（users/roles/permissions + user_roles/role_permissions 纯关联表）与 CRUD 由 user/role/permission 模块既有接口承载，数据库设计报告已定稿，本模块不新增表、不改 schema、不动 `core/deps.py`。

## 2. 分层设计（五文件 + 包标识）

```
src/modules/rbac/
├── __init__.py     包标识
├── model.py        RBAC 域实体归集：re-export User/Role/Permission 与两张关联表（不复制 ORM）
├── schema.py       VO 层：RbacMeRead / MenuRead / PermissionCheckRead + MODULE_MENUS 菜单常量
├── repository.py   只读仓储：RbacRepository（聚合权限码单条 JOIN 查询）
├── service.py      业务判定：RbacService（mine / menu / check，与 require_permission 同语义）
└── api.py          路由层：/rbac 前缀 3 路由，守卫 = Depends(get_current_user)
```

依赖方向：`api → service → repository → model`，与既有模块一致（FastAPI `Depends` 注入 `get_db`，服务层持 `RbacRepository(db)`）。

### 2.1 关键设计决策

1. **判定语义与 `require_permission` 逐字对齐**（superuser 短路 → 精确命中 → `模块:*` 通配，模块前缀 `code.split(":", 1)[0]`，不跨模块）。查询侧结论与守卫侧行为恒一致：`/check` 返回 `allowed=true` ⟺ 该用户能过对应接口的 `require_permission` 守卫。
2. **3 路由仅登录即可访问**，不做权限码校验——查询"自己有什么权限"属自身资源豁免（与 `GET /users/me` 同语义）。
3. **聚合查询走 SQL 而非对象图**：`get_user_permission_codes` 一条 4 表 JOIN（`role_permissions` 起表 → `Role` → `user_roles` → `Permission`）取 `set[str]`，避免逐角色遍历 ORM 关系。`mine()` 中的角色列表才用 `user.roles`（`lazy="selectin"` 立即加载，无 N+1）。
4. **`via` 字段显式化命中途径**：`superuser` / `exact` / `wildcard:<模块>:*` / `none`——比 `require_permission` 只给 403 文案更丰富，供前端做"缺哪个权限、找谁开"的提示。

## 3. 接口文档

统一前缀 `/api/v1`，统一响应包裹 `ResponseSchema`（`{"code": 200, "message": "success", "data": ...}`）；无 token → HTTP 401。

### 3.1 `GET /api/v1/rbac/mine` — 当前用户权限聚合

| 项 | 值 |
|---|---|
| 守卫 | `Depends(get_current_user)` |
| 响应 data | `RbacMeRead`：`user_id` / `username` / `is_superuser` / `roles: RoleRead[]`（嵌套权限）/ `permissions: str[]`（聚合去重、排序） |

示例（operator，持 9 个 `:list` 码）：

```json
{"code": 200, "message": "success",
 "data": {"user_id": 2, "username": "operator", "is_superuser": false,
          "roles": [{"id": 2, "code": "operator", "name": "运营人员", ...}],
          "permissions": ["agent:list", "knowledge:list", "...", "user:list"]}}
```

### 3.2 `GET /api/v1/rbac/mine/menu` — 当前用户可见模块菜单

| 项 | 值 |
|---|---|
| 响应 data | `MenuRead[]`：`module`（9 模块前缀）/ `name`（中文名）/ `permissions`（该用户在该模块持有的码） |

可见规则：持有 `module:*` 或任一 `module:<action>` 即该模块可见；**superuser 返回全部 9 模块**；零权限用户返回 `[]`。

每个菜单项的 `permissions` 数组 = 该用户在该模块持有的权限码（含该模块通配码，排序去重）；**superuser 的可见性按身份判定、不依赖持有码**——若某 superuser 实际未挂任何角色，仍返回 9 个模块，但各模块 `permissions` 为空数组。

9 模块清单（`MODULE_MENUS` 常量，schema.py）：user 用户管理 / role 角色管理 / permission 权限管理 / provider 提供商管理 / model 模型管理 / prompt 提示词管理 / knowledge 知识库管理 / tool 工具管理 / agent 智能体管理。

### 3.3 `GET /api/v1/rbac/check?code=<权限码>` — 单码判定

| 项 | 值 |
|---|---|
| 参数 | `code`（query，必填，缺 → HTTP 422） |
| 响应 data | `PermissionCheckRead`：`allowed: bool` + `via: str`（superuser / exact / `wildcard:<模块>:*` / none） |

判定顺序（与 require_permission 一致）：superuser 短路 → 精确命中 → 模块通配 → 不命中。

## 4. 测试说明

- 用例定义与结果：`docs/test/backend/rbac-module-test-cases.md`（16 条：服务层 8 + API 级 8）、`rbac-module-test-report.md`（回归 78 passed / 2 failed 基线）
- 复现命令：`.venv/Scripts/pytest.exe test/test_rbac_module.py -v`
- 夹具（`test/conftest.py`）：临时 SQLite + 固定种子（admin=1 superuser / operator=2 / zeroperm=3 / disabled=4 / writer=5），`make_token(user_id)` 直签 JWT 绕过验证码
- 覆盖重点：非超管精确命中（writer）、通配命中与模块边界（动态造 `prompt:*` 用户，幂等建数）、superuser 短路、零权限菜单为空、无 token 401、缺参 422
- 全量回归基线：16 条本模块用例计入全量 78 条通过中（其余 62 条为既有模块测试，含接口级鉴权回归 test_rbac.py 27 条）；全量运行另有 2 条已知失败——`test/test_jwt.py::test_my_token`（硬编码 token 已过期）与 `test/test_file_uploader.py::test_upload`（需本地 MinIO :9000），CLAUDE.md 已登记，均与本模块无关、不算回归
- 按钮 → 权限码映射示例（前端侧，完整表见 `app/src/lib/permissions.ts`）：用户管理页的"新建用户"按钮 → `user:create`；"编辑/删除" → `user:update` / `user:delete`；模块只读页（如模型列表页的浏览）→ `model:list`。本地判定由 `PermissionContext` 完成，无需请求后端

## 5. 后续扩展

| 方向 | 说明 |
|---|---|
| 按钮级 / 路由级查询 | 前端已接线（见 §7）：菜单/路由/按钮显隐由 `PermissionContext` 本地判定（数据源 `GET /rbac/mine`）；页面需要"预演"后端拦截结果时可调 `authService.rbac.check(code)` / `.menu()` |
| 缓存 | 权限聚合目前每次请求一条 JOIN；高并发下可在 fakeredis/Redis 加"用户→权限码集合"缓存（角色变更时失效） |
| 审计 | 403 拦截事件可在 `require_permission` 处加日志钩子，配合 system-audit 页展示 |
| 阶段二路由 | `/analytics`、`/conversations` 等阶段二新增路由按 default-deny 挂 `require_permission`，本模块判定语义无需变更 |

## 6. 变更边界（本期不动的东西）

- `core/deps.py:require_permission` 与 9 模块路由守卫：原样保留
- 数据库 schema / alembic 迁移：无变更
- `init_data.py` 种子：无变更（41 码字典 + admin/operator 账号维持现状）

## 7. 前端接线（本次会话补充）

- **API 层**：`app/src/services/api/rbac.ts`（`apiRbacService`，类型与 `rbac/schema.py` 三个 Read 字段镜像；简化项：前端角色元素省略 `RoleRead.id`，嵌套权限元素仅保留 `code` 字段）；`apiAuthService.getMe()` 数据源由 `GET /users/me` 切到 `GET /rbac/mine`（权威去重权限码全集），并透传 `authService.rbac.{mine,menu,check}`；mock 侧 `mockAuthService.rbac` 本地实现同语义判定（码字典取自 `app/src/lib/permissions` 的 `FINE_PERMISSIONS`/`MODULE_MENUS`，与后端 `init_data.py` 同源）
- **上下文**：`PermissionContext` 权限码优先取 `me.permissions`（`/rbac/mine` 直接下发），缺失时回退展平 `roles`；`MeLike` 增加可选 `permissions: string[]`
- **语义不变**：前端显隐只是"少看到"，写操作仍由后端 `require_permission` 拦 403（body 403 → `PermissionError` + `PermBanner` 全局提示）
