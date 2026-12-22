# RBAC 模块（授权功能）— 代码实现计划书

> **For agentic workers:** REQUIRED SUB-SKILL: executing-plans。步骤用 `- [ ]` 跟踪。

**Goal:** 在 `src/modules/rbac/` 建立独立子包，实现授权功能：判断登录成功的用户是否对某个操作（权限码）或菜单有操作权限。交付 3 个新接口（/mine、/mine/menu、/check）+ 分层五文件（api/service/repository/model/schema）+ pytest 用例与测试报告（docs/test/backend）+ 开发手册（docs/implements/rbac），最后走 rongchuang-review-commit-push。

**Architecture:** 授权判定语义与 `core/deps.py:require_permission` 完全一致（superuser 短路 → 精确命中 → `模块:*` 通配，模块边界不跨模块）。RBAC 域数据模型（users/roles/permissions + 两张纯关联表）已存在于 user/role/permission 模块，本期**不新增表、不改 schema**（数据库设计报告定稿），rbac 子包只承载"聚合读取 + 判定"逻辑。

**Tech Stack:** FastAPI + SQLAlchemy 2.0 async + Pydantic v2 + SQLite；测试 pytest + pytest-asyncio + httpx ASGITransport，复用 `test/conftest.py` 夹具（seed/client/auth_headers/make_token，固定用户 admin=1 superuser、operator=2 持 9 个 :list、zeroperm=3 零权限、writer=5 持 user:update）。

**Spec:** 数据库设计说明书 `docs/design/db/数据库设计报告.md`（RBAC 域 5 表）；鉴权规格 `docs/design/plans/rbac-plan.md` §三；路由码字典 conftest 的 41 码（32 细粒度 + 9 通配）。

## Global Constraints

- 不改 `core/deps.py`（已交付的 require_permission 保持原样，避免每次请求多一次聚合查询；服务层自行持有同一判定语义）
- 不新增 alembic 迁移、不改三张 RBAC 表
- 3 个新路由仅登录即可访问（`Depends(get_current_user)`），与 `GET /users/me` 自身豁免同语义——授权查询服务本身不做权限码校验（default 开放给登录用户查询"自己有什么权限"）
- 错误契约沿用 BizException（HTTP 恒 200，body code/message/data）；无 token → HTTP 401
- 代码遵循 CLAUDE.md：PEP8 + 强制类型提示；Python 以 `.venv/Scripts/python3.exe`、测试以 `.venv/Scripts/pytest.exe`
- 任务内不提交 git；交付统一走 rongchuang-review-commit-push（commit 消息用户已指定："feat: rbac模块后端开发全部完毕"）
- 已知测试基线：test_jwt.py::test_my_token、test_file_uploader.py::test_upload 失败不算回归

## 接口契约（本计划的唯一接口规格）

| 路由 | 权限守卫 | 说明 |
|---|---|---|
| `GET /api/v1/rbac/mine` | get_current_user | 当前用户聚合：user_id/username/is_superuser/roles（RoleRead）/permissions（去重权限码列表） |
| `GET /api/v1/rbac/mine/menu` | get_current_user | 当前用户可见模块菜单（module/name/持有的该模块权限码），superuser 返回全部 9 模块 |
| `GET /api/v1/rbac/check?code=xx:yy` | get_current_user | 判定当前用户是否持有 code；返回 allowed + via（superuser/exact/wildcard/none） |

菜单常量（9 模块）：user 用户管理 / role 角色管理 / permission 权限管理 / provider 提供商管理 / model 模型管理 / prompt 提示词管理 / knowledge 知识库管理 / tool 工具管理 / agent 智能体管理。模块可见条件：用户持有 `module:*` 或任一 `module:<action>`。

## 文件结构

| 文件 | 职责 |
|------|------|
| Create `src/modules/rbac/__init__.py` | 包标识 |
| Create `src/modules/rbac/model.py` | RBAC 域实体归集（re-export User/Role/Permission/user_roles/role_permissions），模块文档说明"无新表"；不复制 ORM |
| Create `src/modules/rbac/schema.py` | RbacMeRead / MenuRead / PermissionCheckRead |
| Create `src/modules/rbac/repository.py` | RbacRepository：get_user(user_id)、get_user_permission_codes(user_id)（单条 JOIN 查询）、get_user_role_ids |
| Create `src/modules/rbac/service.py` | RbacService：mine()/menu()/check(code)，判定逻辑与 require_permission 同语义 |
| Create `src/modules/rbac/api.py` | router prefix=/rbac，3 路由 |
| Modify `src/main.py` | 注册 rbac_router |
| Test `test/test_rbac_module.py` | 服务层判定用例 + API 级用例 |
| Create `docs/test/backend/` | 测试用例文档 + 测试报告 |
| Create `docs/implements/rbac/` | 开发手册（doc-coauthoring） |

---

### Task 1: repository + service + 判定语义（TDD）

**Files:** Create model.py / schema.py / repository.py / service.py / __init__.py；Test test/test_rbac_module.py（服务层段）

**Interfaces:**
- Consumes: user/role/permission 模型；conftest 夹具（seed["session_factory"]）
- Produces: `RbacService(db)`：`async def mine(user: User) -> RbacMeRead`、`async def menu(user: User) -> list[MenuRead]`、`async def check(user: User, code: str) -> PermissionCheckRead`；`RbacRepository.get_user_permission_codes(user_id) -> set[str]`

- [ ] **Step 1: 写失败测试（服务层，用 seed 临时库直接跑 RbacService）**

用例（对照 require_permission 判定顺序）：
```
admin（superuser）: check("agent:delete") → allowed=True, via="superuser"
operator: check("user:list") → True via="exact"；check("user:create") → False via="none"
writer（editor 角色持 user:update）: check("user:update") → True via="exact"
通配（动态造 user: 新角色持 prompt:*）: check("prompt:delete") → True via="wildcard:prompt:*"；check("model:list") → False（模块边界）
mine: operator → permissions=9 个 :list；roles 含 operator
menu: operator → 9 模块全可见（各持 1 个 :list）；zeroperm → 0 模块；admin → 9
```

Run: `.venv/Scripts/pytest.exe test/test_rbac_module.py -v -k service`
Expected: FAIL — ModuleNotFoundError/ImportError（src/modules/rbac 不存在）

- [ ] **Step 2: 实现五个文件（按文件结构表）**

要点：`get_user_permission_codes` 用一条 select(Permission.code) 四表 JOIN（user_roles→roles→role_permissions→permissions）；check 判定顺序 = superuser → 精确 → 通配（模块前缀 `code.split(":", 1)[0]`）→ none；menu 的 MODULE_MENUS 常量放 schema.py。

- [ ] **Step 3: 跑测试确认通过**

Run: `.venv/Scripts/pytest.exe test/test_rbac_module.py -v -k service`
Expected: 全绿

---

### Task 2: api + main 注册 + API 级用例（TDD）

**Files:** Create api.py；Modify src/main.py；Test test/test_rbac_module.py（API 段）

**Interfaces:** Consumes: T1 的 RbacService；Produces: 3 路由（见接口契约表）

- [ ] **Step 1: 写失败测试（client + auth_headers）**

```
operator GET /rbac/mine → code=200, data.permissions 长度 9, is_superuser=false
zeroperm GET /rbac/mine/menu → data=[]
admin GET /rbac/mine/menu → 9 模块
operator GET /rbac/check?code=agent:delete → allowed=false via=none
admin   GET /rbac/check?code=agent:delete → allowed=true via=superuser
无 token GET /rbac/mine → HTTP 401
operator GET /rbac/check（无 code 参数）→ 422（query 必填）
```

Run: `.venv/Scripts/pytest.exe test/test_rbac_module.py -v -k api`
Expected: FAIL（路由不存在 404）

- [ ] **Step 2: 实现 api.py + 注册到 main.py（include_router，prefix=/api/v1）**

- [ ] **Step 3: 跑测试 + 全量回归**

Run: `.venv/Scripts/pytest.exe -v`
Expected: test_rbac_module 全绿；基线 2 个已知失败外全过

---

### Task 3: 测试交付物（docs/test/backend）

**Files:** Create `docs/test/backend/`（测试用例说明 + 测试报告）

- [ ] **Step 1: 生成测试报告（跑全量，记录结果）与用例文档（服务层判定矩阵 + API 用例表，对照 rbac-plan 用例语义）**

Run: `.venv/Scripts/pytest.exe -v > 报告数据`
Expected: 基线 2 失败外全绿；文档含通过数/失败数/已知失败说明

---

### Task 4: 开发手册（docs/implements/rbac，doc-coauthoring）

**Files:** Create `docs/implements/rbac/`

- [ ] **Step 1: 按 doc-coauthoring 流程产出开发手册（模块定位/分层设计/接口文档/测试说明/后续扩展）**

---

### Task 5: rongchuang-review-commit-push（交付）

- [ ] **Step 1: 并行双审查 → 用户确认"审查通过"（硬门槛）**
- [ ] **Step 2: 提交（用户指定消息 "feat: rbac模块后端开发全部完毕"，范围含 src/main.py + rbac 包 + 测试 + 两份文档目录）**
- [ ] **Step 3: `git push github Feat_rbac_module`（非 master，先确认目标分支；禁止 force push；不动 origin）**
