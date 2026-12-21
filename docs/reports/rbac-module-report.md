# RBAC 授权功能 模块开发报告

| 项 | 值 |
|---|---|
| 日期 | 2026-12-18 |
| 模块 | RBAC 接口级鉴权（授权功能） |
| 分支 | `Feat_rbac_auth` |
| 上游文档 | `docs/reports/rbac-test-report.md`（测试环，2026-12-18） |
| 写作流程 | 按 `doc-coauthoring` 结构化流程执行（上下文核对 → 分节起草 → 实测数字校验）；子智能体场景无交互用户，阶段 1/3 以「实测核对替代澄清提问、全文数字逐条复跑校验」形式完成 |
| 本报告数字口径 | 挂码处数 = `grep -c "Depends(require_permission" src/modules/*/api.py` 实测值（2026-12-18 复跑），与开发环转述不一致处以本报告实测为准，差异在 §5 注明 |

## 1. 概览

**模块目标**：在既有 RBAC 基础 CRUD 之上实现**接口级授权**——判断登录成功的用户是否对当前操作/接口有权限（`require_permission(code)` 依赖工厂 + 全模块路由挂权限码 + 种子数据同步）。

**交付边界（本期做了什么）**：

| 项 | 内容 |
|---|---|
| 做了 | `src/core/deps.py` 新增 `require_permission` 依赖工厂；9 个模块（user/role/permission/provider/model/prompt/knowledge/tool/agent）共 72 处现存路由挂码；`init_data.py` 种子同步（41 权限码 / 2 角色 / 3 用户）；`test/conftest.py` + `test/test_rbac.py` 26 条用例 |
| 明确不做 | UI 权限勾选/菜单显隐（归阶段二，rbac-plan §四）；`/analytics`、`/conversations`、`/dashboard` 路由（本期不存在，阶段二按 default-deny 挂码）；映射表 3 条「空行」路由（user `PUT /{user_id}`、model `POST /{id}/test`、prompt `DELETE /{id}/versions/{vid}`，代码无此路由，按台账 Ruling 跳过）；任务内 git 提交（走后续 `rongchuang-review-commit-push` 流程） |

## 2. 设计依据

| 文档 | 依据内容 |
|---|---|
| `docs/design/plans/rbac-plan.md` §二 | 物理模型定稿：RBAC 5 表（users / roles / permissions / user_roles / role_permissions），已对照 ORM 与 `chenguang.db` 收敛 |
| `docs/design/plans/rbac-plan.md` §三 | 授权核心设计：`require_permission` 依赖契约、判定顺序（401 → superuser 短路 → 精确命中 → 模块通配命中 → 403 缺码文案）、权限码字典（PRD §4 为唯一权威 + 3 条解析规则：固定放行 / 自身资源豁免仅 `GET /users/me` / 鉴权范围）、§三 10 条测试用例表 |
| `docs/design/plans/rbac-plan.md` §五 | 种子数据同步规则：PERM_DEFS 升级为 PRD §4 字典全集、新增 operator 演示账号（9 个 `:list` 码）、admin 角色授权 |
| `docs/design/plans/rbac-impl-plan.md` | 代码实现计划书：7 个 Task（依赖工厂 + 夹具 + 逐模块接线 + 种子同步 + 端到端冒烟 + 交付），及其**路由 ↔ 权限码映射表**（逐行挂码契约） |
| `docs/design/db/数据库设计报告.md` + `script.sql` + `init_data.sql` | RBAC 5 表 DDL 与种子：权限码 41 条（细粒度 32 + 模块通配 9）/ 角色 2 / 用户 3（admin / operator / zhangsan） |

## 3. 实现说明

### 3.1 `require_permission` 判定顺序（`src/core/deps.py`，与 rbac-plan §三.1 逐行等价）

| 序 | 判定 | 结果 |
|---|---|---|
| 1 | token 无效 / 过期（`get_current_user` 内 `verify_jwt` 失败） | 401 |
| 2 | 用户不存在 / `is_active=False` | 401 |
| 3 | `is_superuser=True` | 直接放行（短路） |
| 4 | 目标码 `code` ∈ 用户角色聚合权限码集合 | 放行 |
| 5 | 集合含通配码 `模块:*` 且模块前缀与 `code` 一致（`code.split(":", 1)[0]`，模块边界，`user:*` 不命中 `role:*`） | 放行 |
| 6 | 均不命中 | `BizException(403, "缺少权限: <code>")`（HTTP 恒 200，body `code=403`） |

### 3.2 各模块接线统计（grep 实测，2026-12-18）

挂码处数 = 各模块 `api.py` 内 `Depends(require_permission("..."))` 出现次数（不含 import 行）。

| 模块 | 挂码处数（实测） | 与开发环转述 | 差异说明 |
|---|---|---|---|
| user | 7 | 7 | ✅ 一致（含 `GET ""`、`GET /search`、`GET /{user_id}`、`GET /{user_id}/roles` 共 4 处 `user:list`，`/me` 仅登录豁免） |
| role | 7 | 6 | ⚠️ 开发环少计 1 处（role 实际 3 处 `role:list` + create/assign×2/delete 共 7 处） |
| permission | 6 | 6 | ✅ 一致 |
| provider | 6 | 6 | ✅ 一致 |
| model | 5 | 5 | ✅ 一致 |
| prompt | 8 | 8 | ✅ 一致 |
| knowledge | 15 | 16 | ⚠️ 开发环多计 1 处（现存路由即 15 条，无遗漏） |
| tool | 8 | 8 | ✅ 一致 |
| agent | 10 | 11 | ⚠️ 开发环多计 1 处（现存路由即 10 条，无遗漏） |
| **合计** | **72** | 74 | 差 2 处为 role +1 / agent −1 / knowledge −1 的净差 |

测试报告 §3.1 已逐行核销：**全部现存路由 100% 挂码，无「映射表有、代码未挂」与「代码挂了、映射表没有」两类偏差**（映射表 3 处空行按 Ruling 跳过，见 §5）。

### 3.3 种子数据同步规则与幂等性（`init_data.py`）

| 项 | 实测/核对值 |
|---|---|
| `PERM_DEFS` 条数 | 41（细粒度 32 + 模块通配 9，逐行 grep 计数） |
| 角色 | 2：admin、operator |
| 演示用户 | 3：admin（is_superuser）、operator（挂 9 个 `:list` 码）、zhangsan |
| admin 角色授权 | 全量 41 条（`chenguang.db` 实测 role_id=1 的 `role_permissions` 41 行；与 rbac-plan §五「9 个通配码」表述的偏差见 §5） |
| 幂等性 | 开发环已验证：重复执行 `init_data.py` 后 permissions=41 稳定，不重复插入 |

## 4. 测试结果

引用 `docs/reports/rbac-test-report.md`（测试环，2026-12-18）结论，并于 2026-12-18 复跑 `pytest test/test_rbac.py -q` 确认现状：

| 项 | 结果 | 佐证 |
|---|---|---|
| RBAC 专项 `test/test_rbac.py` | **26 passed / 0 failed / 0 skipped**（本报告复跑 26 passed in 2.06s） | 测试报告 §2.1 |
| 全量回归 `pytest -q` | **61 passed / 2 failed**，2 条失败均为已登记基线（`test_jwt::test_my_token` 硬编码 token 过期；`test_file_uploader::test_upload` 本机 MinIO 未启动），**非回归** | 测试报告 §2.2 |
| rbac-plan §三 10 条用例核销 | **10/10**，每条指向 `test/test_rbac.py` 具体函数 | 测试报告 §1.1 核销表 |
| API 覆盖率 | 映射表 9 模块**全部现存路由 100% 挂码**；用例直接断言覆盖 22 条路由，其余为同权限码等价验证或外部服务/业务副作用受限 | 测试报告 §3 |

## 5. 已知问题与遗留

以测试报告「偏差与观察项」及实测核对为准，逐条注明（未修改任何产品代码）：

| # | 问题 | 说明 / 处置 |
|---|---|---|
| K1 | 映射表 3 处「空行」 | user `PUT /{user_id}`、model `POST /{id}/test`、prompt `DELETE /{id}/versions/{vid}` 在后端无此路由，按执行期台账 Ruling 跳过接线；阶段二补路由时按映射表挂 `user:update` / `model:list` |
| K2 | 用例 #7（通配不跨模块）验证层差异 | rbac-plan 用例表写 API 层 `GET /roles/search`；实际由框架级探针 `test_wildcard_module_boundary`（持 `user:*` 访问需 `role:list` 的探针 → 403）验证，API 级 403 证据取自 operator 缺 `role:assign` 的 `PUT /roles/1/permissions`。语义等价、同一判定函数 |
| K3 | 文档与实现的 admin 授权表述偏差 | rbac-plan §五 字面「admin 角色权限 = 全部 9 个模块通配码」；实现为 admin 授**全量 41 条**（`chenguang.db` 实测 41 行）。行为等价（通配码已覆盖全部细粒度码），**文档表述待统一** |
| K4 | 现网库 id 偏差 | `chenguang.db` 中 operator id=3（zhangsan id=2）；测试库/rbac-plan 以 operator id=2 为准（夹具独立造数）。仅 id 偏差，不影响判定 |
| K5 | 基线失败 2 条 | `test_my_token`（硬编码 token 过期，CLAUDE.md 已登记）、`test_file_uploader`（MinIO 未启动，环境依赖），均非本期回归 |
| K6 | 开发环挂码数与 grep 实测差异 | role 6→7、knowledge 16→15、agent 11→10（§3.2 表），以 grep 实测为交付口径 |

## 6. 交付物清单

按 `git status --short` / `git diff --stat` 实测核对（2026-12-18，工作区未提交状态为预期，本任务不提交 git）：

### 6.1 本期 RBAC 产物（未跟踪 `??`）

| 文件 | 说明 |
|---|---|
| `src/core/deps.py`（`M`） | `require_permission` 依赖工厂 |
| `src/modules/{user,role,permission,provider,model,prompt,knowledge,tool,agent}/api.py`（9 个，`M`） | 逐路由挂权限码 |
| `init_data.py`（`??`） | 种子数据同步（41/2/3，幂等） |
| `test/conftest.py`（`??`） | 临时 SQLite + 种子 + ASGITransport client + `make_token` 夹具 |
| `test/test_rbac.py`（`??`） | 26 条用例（含 10 条 rbac-plan 用例转写） |
| `docs/design/plans/rbac-impl-plan.md`（`??`） | 代码实现计划书 |
| `docs/design/db/`（`??`） | 数据库设计报告 / ER 图 / `script.sql` / `init_data.sql` |
| `docs/reports/rbac-test-report.md` | 单元测试报告 |
| `docs/reports/rbac-module-report.md` | 本报告 |
| `bootstrap_db.py`、`wait_ready.py`（`??`） | 建库/迁移/损坏重建与就绪探测脚本 |
| `.claude/agents/`（`??`） | 开发/测试/文档三个子智能体定义 |

### 6.2 工作区其他改动（`M` / `??`，非 RBAC 授权产物，如实列出）

| 文件 | 备注 |
|---|---|
| `src/core/base_model.py` | `BigInteger().with_variant(Integer, "sqlite")`（SQLite 自增适配，测试夹具依赖） |
| `src/core/config.py` | `DATABASE_URL` 改为本地 `sqlite+aiosqlite:///./chenguang.db` |
| `src/infra/redis_cache.py` | fakeredis 内存实现适配 |
| `docker/docker-compose.yaml` | 可选基础设施 |
| `docs/ui/v1~v9_*.html`（9 个）、`.vscode/settings.json` | UI 原型与本地设置 |
| `docs/design/ui/ChenguangAgentDesign.md`、`material/`、`启动项目.md` | 设计稿与启动说明 |
