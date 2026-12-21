# RBAC 接口级鉴权 — 代码实现计划书

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 PRD V2 的 RBAC 授权：`require_permission` 鉴权依赖 + 全部 10 个模块接口挂权限码 + 种子数据同步，使 403/401/superuser 放行/通配匹配行为与 rbac-plan.md 的 10 条用例一一对应。

**Architecture:** 前后端分离，本计划**只动后端**。核心是 `core/deps.py` 的依赖工厂 `require_permission(code)`：先走 `get_current_user`（token 无效 401 / 用户不存在 401 / 停用 401——现状已有），superuser 短路放行，否则收集 `user.roles[*].permissions[*].code` 集合做精确匹配 + `模块:*` 通配匹配，不命中抛 `BizException(code=403, message="缺少权限: <code>")`。各模块 `api.py` 路由按 rbac-plan.md §三 的字典逐路由挂 `Depends(require_permission("..."))`。

**Tech Stack:** FastAPI、SQLAlchemy 2.0 async、SQLite（测试用临时文件库 + `Base.metadata.create_all`）、pytest + pytest-asyncio、httpx ASGITransport；venv 可执行文件（`.venv/Scripts/pytest.exe`、`.venv/Scripts/python3.exe`）。

**Spec:** [rbac-plan.md](rbac-plan.md)（§三 接口级鉴权规格 + §五 种子规则）+ [PRD](../../prd/PROJECT_SPEC_V2.md)（§4 字典、§6 验收）

## Global Constraints

- 不修改 `app/` 任何前端文件（PRD §8 决定 3）
- 不新增 alembic 迁移；三张 RBAC 表结构不动（rbac-plan T2）
- 权限码拼写逐字采用 PRD §4 字典；`tool:create`/`knowledge:create` 不存在，创建接口挂 `:update`
- 403 契约：HTTP 恒 200，body `{"code":403,"message":"缺少权限: <码>","data":null}`（沿用 `BizException` 全局处理器）
- 固定放行仅两条：`GET /captcha`、`POST /auth/login`；`GET /users/me` 仅登录
- 交付遵循项目流程：任务内**不提交 git**，全部完成后走 `rongchuang-review-commit-push`（双审查 → 用户指定 commit 消息 → 提交 → push github）
- 测试命令一律用 venv 可执行文件；已知基线：`test/test_jwt.py::test_my_token` 过期失败不算回归

## Review Focus

1. 通配匹配模块边界：`user:*` 命中 `user:list`，**不**命中 `role:list`（T1 用例钉死）
2. 写操作永不豁免：0 权限用户 `PUT /users/{本人}/roles` → 403（T2 用例钉死）
3. `GET /users/{id}/roles`（id=本人）不豁免、需 `user:list`（T2 用例钉死）
4. 停用用户持未过期 token → 401（`get_current_user` 现状已含 is_active 检查，不改，T4 用例钉死）
5. 无 token 调任何受保护接口 → 401（T2 用例钉死）

## 文件结构

| 文件 | 职责 |
|------|------|
| Modify `src/core/deps.py` | 新增 `require_permission(code: str)` 依赖工厂 |
| Modify `src/modules/{user,role,permission,provider,model,prompt,knowledge,tool,agent}/api.py` | 逐路由挂 `Depends(require_permission("..."))` |
| Modify `init_data.py` | PERM_DEFS 升级为字典全集（+9 通配）；operator 角色 = 9 个 `:list`；新增 operator 演示账号 |
| Create `test/conftest.py` | 临时 SQLite + 种子 + ASGITransport client + `make_token(user_id)` 夹具 |
| Create `test/test_rbac.py` | rbac-plan 10 条用例的 pytest 转写 |

路由 ↔ 权限码映射表（本计划的接口契约，实现时逐行对照）：

| 模块路由（`@router.<verb> <path>`） | 权限码 |
|---|---|
| user `GET ""`、`GET /{user_id}`、`GET /search`、`GET /{user_id}/roles` | `user:list` |
| user `PUT /{user_id}`（空行：现有代码无此路由；若后续新增，挂 `user:update`） | `user:update` |
| user `POST ""` | `user:create` |
| user `PUT /{user_id}`、`PUT /{user_id}/roles` | `user:update` |
| user `DELETE /{user_id}` | `user:delete` |
| user `GET /me` | （仅登录，已挂 get_current_user） |
| role `GET ""`、`GET /{role_id}`、`GET /search` | `role:list` |
| role `POST ""` | `role:create` |
| role `PUT /{role_id}`、`PUT /{role_id}/permissions` | `role:assign` |
| role `DELETE /{role_id}` | `role:delete` |
| permission `GET ""`、`GET /{id}`、`GET /search` | `permission:list` |
| permission `POST ""`、`PUT /{id}` | `permission:update` |
| permission `DELETE /{id}` | `permission:delete` |
| provider `GET ""`、`GET /{id}` | `provider:list` |
| provider `POST ""` | `provider:create` |
| provider `PUT /{id}`、`POST /{id}/test` | `provider:update` |
| provider `DELETE /{id}` | `provider:delete` |
| model `GET ""`、`GET /{id}`、`POST /{id}/test`（空行：现有代码无此路由；若后续新增，挂 `model:list`） | `model:list` |
| model `POST ""` | `model:create` |
| model `PUT /{id}` | `model:update` |
| model `DELETE /{id}` | `model:delete` |
| prompt `GET ""`、`GET /{id}`、`GET /{id}/versions` | `prompt:list` |
| prompt `POST ""` | `prompt:create` |
| prompt `PUT /{id}`、`POST /{id}/publish`、`POST /{id}/rollback` | `prompt:update` |
| prompt `DELETE /{id}`（含 `DELETE /{id}/versions/{vid}`：现有代码无此路由，若后续新增挂 `prompt:delete`） | `prompt:delete` |
| knowledge 全部 `GET`（含 `POST /{kb}/retrieval-test`：检索测试按 PRD 字典挂 `knowledge:list`） | `knowledge:list` |
| knowledge `POST ""`、`POST /{kb}/documents`、`POST /{kb}/documents/{doc}/retry`、`PUT /{kb}`、`PUT /{kb}/config`、`PUT /{kb}/segments/{seg}` | `knowledge:update` |
| knowledge `DELETE /{kb}`、`DELETE /{kb}/documents/{doc}`、`DELETE /{kb}/segments/{seg}` | `knowledge:delete` |
| tool `GET ""`、`GET /{id}`、`POST /{id}/test` | `tool:list` |
| tool `POST ""`、`PUT /{id}`、`POST /{id}/enable`、`POST /{id}/disable` | `tool:update` |
| tool `DELETE /{id}` | `tool:delete` |
| agent `GET ""`、`GET /{id}`、`GET /{id}/versions` | `agent:list` |
| agent `POST ""`、`PUT /{id}`、`POST /{id}/start`、`POST /{id}/stop`、`POST /{id}/publish` | `agent:update` |
| agent `DELETE /{id}`、`POST /{id}/rollback` | `agent:delete` |

---

### Task 1: `require_permission` 依赖工厂 + 单元用例

**Files:**
- Modify: `src/core/deps.py`
- Test: `test/test_rbac.py`（建骨架：迷你 app + `dependency_overrides` 的 5 条框架级用例，对应 rbac-plan 用例表 #2/#4/#5/#6/#7；#1/#3/#8/#9/#10 由 T2/T4 的 API 级用例覆盖）

**Interfaces:**
- Consumes: `get_current_user`（deps.py 现状）、`User`/`Role`/`Permission` 模型、`BizException`、FastAPI `dependency_overrides`
- Produces: `def require_permission(code: str) -> Callable[[User], Awaitable[User]]` —— 路由上以 `Depends(require_permission("user:create"))` 使用；校验通过返回当前 `User`，否则抛 `BizException(403)`

- [ ] **Step 1: 写失败测试（test/test_rbac.py，建骨架）**

直接 `await` 内部依赖不可行（默认参数是 `Depends` 占位符，只有 FastAPI 框架会解析它），所以 T1 用**最小 FastAPI app + httpx ASGITransport + `dependency_overrides`** 走真实框架路径。5 个用例（对照 rbac-plan 用例表）：

```python
# 迷你 app：单路由 @app.get("/p") 挂 Depends(require_permission(待测码))
# 每个用例前置：app.dependency_overrides[get_current_user] = lambda: _user(权限码列表, is_superuser)
# 断言：HTTP 恒 200（BizException 全局处理器），body["code"] ∈ {200, 403}，403 时 message 文案

@pytest.fixture()
def mini_app(): ...   # 每次新建 FastAPI 实例，避免用例间 override 串扰

async def test_require_permission_exact_hit():      # 持 user:list  → code==200
async def test_wildcard_hit():                      # 仅持 user:*    → code==200
async def test_wildcard_module_boundary():           # 仅持 user:* 校验 role:list → code==403 且 message=="缺少权限: role:list"
async def test_superuser_bypass():                  # 0 权限 superuser → code==200
async def test_missing_permission_403_message():     # 持 user:list 校验 user:create → code==403 且 message=="缺少权限: user:create"
```

（各用例 `@pytest.mark.asyncio`；瞬态 `User(roles=[Role(permissions=[...])])` 的关系属性是显式赋值，无需 DB。）

- [ ] **Step 2: 跑测试确认失败**

Run: `.venv/Scripts/pytest.exe test/test_rbac.py -v`
Expected: FAIL — `ImportError: cannot import name 'require_permission'`

- [ ] **Step 3: 实现 `require_permission`（src/core/deps.py 追加）**

```python
def require_permission(code: str):
    """接口级鉴权依赖工厂。路由用法：Depends(require_permission("user:create"))。
    校验通过返回当前 User；superuser 短路放行；否则 403（HTTP 恒 200，body code=403）。"""
    async def _check(user: User = Depends(get_current_user)) -> User:
        if user.is_superuser:
            return user
        codes = {p.code for r in user.roles for p in r.permissions}
        module = code.split(":", 1)[0]
        if code in codes or f"{module}:*" in codes:
            return user
        raise BizException(code=403, message=f"缺少权限: {code}")
    return _check
```

要点（实现者照此写，不另做选择）：工厂在路由装饰时求值，返回 `_check` 依赖；通配判定只看 `code` 自身前缀模块；403 message 固定文案 `缺少权限: <code>`；`BizException` 已被全局异常处理器接住（HTTP 200 + body code=403），不改异常层。

- [ ] **Step 4: 跑测试确认通过**

Run: `.venv/Scripts/pytest.exe test/test_rbac.py -v`
Expected: 5 passed

- [ ] **Step 5: 不提交（交付在 Task 7 统一走 rongchuang-review-commit-push）**

---

### Task 2: 测试夹具（conftest）+ user 模块接线 + API 级用例 1/2/3/5/8/9

**Files:**
- Create: `test/conftest.py`
- Modify: `src/modules/user/api.py`（按映射表挂 8 处：GET 4 处 `user:list`（含 `/{user_id}/roles`）、POST `user:create`、PUT 2 处 `user:update`、DELETE `user:delete`；`/me` 不动）
- Test: `test/test_rbac.py`（追加 API 级用例）

**Interfaces:**
- Consumes: Task 1 的 `require_permission`；`src.infra.database.get_db`（覆盖对象）、`src.utils.jwt_utils.encode_jwt`
- Produces: conftest 夹具供 T3–T5 复用——`client`（httpx AsyncClient，ASGITransport，app 内 `get_db` 已覆盖为临时库）、`seed`（临时库已建表并写入固定种子：权限码全集 + admin/operator 角色 + admin/operator 两用户）、`make_token(user_id) -> str`（`encode_jwt({"sub": str(user_id)})`）

- [ ] **Step 1: 建 test/conftest.py**

```python
@pytest.fixture(scope="session")
def client(tmp_path_factory):  # 临时文件 SQLite（aiosqlite 不支持 :memory: 跨连接）
    db_file = tmp_path_factory.mktemp("db") / "test.db"
    # 1) 覆盖 get_db：async_sessionmaker(f"{sqlite+aiosqlite}////{db_file}") 的会话生成器
    # 2) import src.main.app 后：
    #    from src.infra.database import get_db
    #    app.dependency_overrides[get_db] = override_get_db
    # 3) 建表：async with engine.begin() as c: await c.run_sync(Base.metadata.create_all)
    # 4) 种子（与 init_data.py T6 后的定义对齐，此处硬编码最小集）：
    #    权限码 = rbac-plan §五 字典全集（细粒度 27 码 + 9 通配 = 36 条）
    #    角色 admin(36 全) / operator(9 个 :list)
    #    用户 admin(is_superuser=True, id 自增 1) / operator(id 自增 2, 密码 123456 bcrypt 哈希)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app)) as ac:
        yield ac
```

`make_token` 直接 `encode_jwt({"sub": str(user_id)})`（绕过 captcha，与 test_jwt.py 现状手法一致）。

- [ ] **Step 2: 写失败测试（追加 6 个 API 级用例）**

```python
# 用例1 无 token:  GET /api/v1/users/search → body code==401
# 用例2 无 create: operator token POST /api/v1/users → code==403 且 message 含 "user:create"
# 用例3 写不豁免:  operator token PUT /api/v1/users/2/roles → code==403 含 "user:update"
# 用例5 superuser: admin token PUT /api/v1/users/2/roles → 200 code==200
# 用例8 /me 豁免:  operator token GET /api/v1/users/me → code==200
# 用例9 /{id}/roles 不豁免: operator 有 user:list 能 GET 通过（改 0 权限用户断言 403：
#          夹具另造 0 权限用户 zeroperm(id=3)，断言 GET /users/3/roles → 403 含 "user:list"）
```

（user 创建需合法 body：照 user/schema.py 的 UserCreate 字段填最小值。）

- [ ] **Step 3: 跑测试确认失败**

Run: `.venv/Scripts/pytest.exe test/test_rbac.py -v`
Expected: 6 个新用例 FAIL（现状 user 接口 0 鉴权：无 token 也 200/500、403 断言不成立）

- [ ] **Step 4: 接线 src/modules/user/api.py**

按本计划"路由 ↔ 权限码映射表" user 段 8 行，逐路由追加 `Depends(require_permission("..."))`；`GET /me` 保持现状（仅登录）。

- [ ] **Step 5: 跑测试确认通过 + 全量回归**

Run: `.venv/Scripts/pytest.exe -v`
Expected: test_rbac 全绿；基线 `test_jwt.py::test_my_token` 仍失败（已知，不算回归）；其余全过

---

### Task 3: role / permission 模块接线 + 用例

**Files:**
- Modify: `src/modules/role/api.py`（4 行映射）、`src/modules/permission/api.py`（3 行映射）
- Test: `test/test_rbac.py`

**Interfaces:** Consumes: T2 夹具；Produces: 无新接口

- [ ] **Step 1: 写失败测试**

```python
# operator(仅 :list 码) PUT /api/v1/roles/1/permissions → 403 含 "role:assign"
# admin(通配)  POST /api/v1/roles → 200（body 按 RoleCreate 最小字段）
# operator      GET /api/v1/roles/search → 200（role:list 命中）
```

- [ ] **Step 2: 跑确认失败 → Step 3: 按映射表接线（role 4 路由 + permission 3 路由）→ Step 4: 跑 test_rbac.py 全绿**

Run: `.venv/Scripts/pytest.exe test/test_rbac.py -v` → Expected: PASS

---

### Task 4: provider / model / prompt / knowledge / tool / agent 接线 + 用例

**Files:**
- Modify: 上述 6 个模块 `api.py`（映射表剩余 31 行）
- Test: `test/test_rbac.py`

**Interfaces:** Consumes: T2 夹具；Produces: 无

- [ ] **Step 1: 写失败测试（每模块代表性 1–2 条，覆盖字典里最易错的两类）**

```python
# model POST /{id}/test 是"读语义挂 :list"：operator GET /models/1/test → 200；
#          0 权限用户 → 403 含 "model:list"
# agent POST /{id}/rollback 挂 :delete：operator → 403 含 "agent:delete"；admin → 200
# knowledge POST /{kb}/documents 挂 :update：operator → 403 含 "knowledge:update"
# tool POST ""(创建) 挂 :update：operator → 403 含 "tool:update"
# prompt POST "" 挂 :create：operator → 403 含 "prompt:create"
# 停用用户 401（rbac-plan 用例10）：夹具造 disabled 用户(id=4, is_active=False)，
#          其 token 调 GET /users/search → 401
```

（业务实体缺失导致的 500 不算本任务失败：断言前先用 admin token 造好被操作对象，保证请求到达鉴权层之前的路由参数合法。）

- [ ] **Step 2: 跑确认失败 → Step 3: 按映射表接线 31 行 → Step 4: 全量**

Run: `.venv/Scripts/pytest.exe -v`
Expected: 全绿（基线 test_my_token 除外）

---

### Task 5: 种子数据同步（init_data.py）

**Files:**
- Modify: `init_data.py`

**Interfaces:** Consumes: rbac-plan §五 种子规则；Produces: 与 T2 夹具一致的种子定义（两侧必须同步，改一处查另一处）

- [ ] **Step 1: 改 init_data.py**

1. `PERM_DEFS` 扩为字典全集：现 12 条保留（全部在字典内，无需删），新增 14 条细粒度码（provider/model/prompt/knowledge/tool/agent 的 `:list/:update/:delete` 按映射表）+ 4 个通配码（`provider:*`、`user:*`、`role:*`、`permission:*`——现有 5 个通配保留）
2. `ROLE_DEFS` 不动；`viewer_perms` 改为 9 个 `:list` 码（user/role/permission/provider/model/prompt/knowledge/tool/agent），operator 角色随之持有
3. 新增演示账号：`OPERATOR_CREDENTIALS = ("operator", "123456", "operator@example.com")`，`is_superuser=False`，挂 operator 角色（幂等写法与 admin 一致：先查 username 存在则跳过）

- [ ] **Step 2: 验证幂等与一致性**

Run: `.venv/Scripts/python3.exe init_data.py`（对开发库 chenguang.db 跑两次）
Expected: 两次均成功；第二次 0 新增（幂等）；随后 `sqlite3 chenguang.db "select count(*) from permissions"` = 36、users 含 operator

- [ ] **Step 3: 与夹具同步检查**

Run: 对照 T2 conftest 种子的权限码集合与本任务 PERM_DEFS 全集，逐一比对
Expected: 完全一致（36 码）；不一致则同步修正夹具

---

### Task 6: 端到端冒烟 + 全量回归

**Files:**
- Test: `test/test_rbac.py`（若冒烟发现缺口则补用例）

- [ ] **Step 1: 冒烟（真实服务）**

Run: `.venv/Scripts/python3.exe -m uvicorn src.main:app --port 8080` → 浏览器/curl：
1. admin 登录（/api/v1/captcha + /api/v1/auth/login）拿 token → 各模块写接口抽查 200
2. operator/123456 登录 → `GET /users/search` 200、`POST /users/` 403（message 指明缺码）
3. 无 token 直调 `GET /api/v1/models` → 401

- [ ] **Step 2: 全量回归 + 对照 rbac-plan 10 条用例表逐条打勾**

Run: `.venv/Scripts/pytest.exe -v`
Expected: 全绿；10 条用例与 pytest 函数一一对应（在 test_rbac.py 内按 rbac-plan 编号注释标注）

---

### Task 7: rongchuang-review-commit-push（交付）

- [ ] **Step 1: 并行双审查**（AI-Review-Agent 独立审改动 diff + 对照 PRD §6 验收；My-Review-Agent 生成自查清单）→ 有问题修复并复验 → **用户确认"通过"**
- [ ] **Step 2: 提交**：与用户确认提交范围（默认：`src/core/deps.py` + 8 个模块 `api.py` + `init_data.py` + `test/conftest.py` + `test/test_rbac.py`）与 commit 消息（用户指定，未给则询问）
- [ ] **Step 3: 推送**：`git push github master`；失败先诊断，禁止 force push；不动 origin
