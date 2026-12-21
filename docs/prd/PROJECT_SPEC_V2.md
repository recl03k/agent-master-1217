# 辰光Agent平台 — 需求文档 V2（PRD）

> 版本：V2.0 ｜ 日期：2026-12-17 ｜ 状态：待审
> 上一版：`docs/PROJECT_SPEC.md`（V1，部分章节已过期，见其头部标注）
> 本文档是 V1 的完整延续：V1 中仍然准确的架构/规范章节直接沿用，不再重复全文；V2 在 V1 基础上新增 **RBAC 接口级鉴权** 需求，并登记 **智能助手** 为后续阶段需求。

---

## 一、变更记录（相对 V1）

| # | 变更 | 说明 |
|---|------|------|
| 1 | 修正 V1 状态表 | V1 中"Agent/模型/Prompt/知识库/工具等业务模块待实现"已过时：`provider/model/prompt/knowledge/tool/agent` 后端五件套均已实现。V2 以代码实际状态为准。 |
| 2 | 新增需求：RBAC 接口级鉴权 | 认证（登录/JWT/验证码）已实现；授权（用户是否有权限操作资源）未实现。本版本补齐授权，采用接口级强控（方案 A，见 §7 附录）。 |
| 3 | 登记需求：智能助手 | 本期不做，仅登记范围，见 §5。 |
| 4 | 新增权限码字典 | 全量接口 → 权限码映射见 §4。 |

## 二、范围

**本期（V2 实现）**：RBAC 授权 —— 接口级权限校验。
**非目标**：智能助手（阶段二）；不改造现有 RBAC 数据模型与 CRUD 接口；不引入新的权限数据源。

## 三、现状基线（截至 2026-12-17，以代码为准）

| 能力 | 状态 |
|------|------|
| 认证：登录（验证码 + 用户名密码 + JWT 30 分钟） | ✅ 已实现（`modules/auth`、`modules/captcha`） |
| `get_current_user`：token → 当前用户（含 roles，selectin 立即加载） | ✅ 已实现（`core/deps.py`） |
| 用户/角色/权限 CRUD + 分配接口 | ✅ 已实现（`modules/user/role/permission`） |
| 授权：接口级权限校验 | ❌ 未实现，本版本补齐 |
| `is_superuser` 绕过机制 | ⚠️ 字段存在但未生效，本版本定义其语义 |

## 四、权限码字典（RBAC：接口 → 权限码）

编码规范：`模块:动作`，动作 ∈ {`list`, `create`, `update`, `delete`}；
整模块管理权用通配码 `模块:*`（匹配该模块下任意权限码）。

> **与现有种子的关系（迁移规则，取代原"只加不删"）**：§4 字典是 `permissions`
> 表的**唯一权威来源**（single source of truth），`init_data.py` 同步更新。
> 旧的 `agent:*`、`model:*` 等模块通配码保留（与通配语义兼容，管理员角色继续持有）；
> 新增细粒度码（`user:list` 等）按需增补，冲突以本字典为准。
> 对已初始化的环境，`bootstrap_db.py` 的幂等重建路径覆盖种子数据更新。

| 模块 | 接口 | 方法 | 权限码 |
|------|------|------|--------|
| user | `/users/`、`/users/{id}`、`/users/search`、`/users/me` | GET | `user:list` |
| user | `POST /users/` | POST | `user:create` |
| user | `PUT /users/{id}`、`PUT /users/{id}/roles` | PUT | `user:update` |
| user | `DELETE /users/{id}` | DELETE | `user:delete` |
| role | `/roles/`、`/roles/{id}`、`/roles/search` | GET | `role:list` |
| role | `POST /roles/` | POST | `role:create` |
| role | `PUT /roles/{id}`、`PUT /roles/{id}/permissions` | PUT | `role:assign` |
| role | `DELETE /roles/{id}` | DELETE | `role:delete` |
| permission | `/permissions/`、`/permissions/{id}`、`/permissions/search` | GET | `permission:list` |
| permission | `POST /permissions/`、`PUT /permissions/{id}` | POST / PUT | `permission:update` |
| permission | `DELETE /permissions/{id}` | DELETE | `permission:delete` |
| provider | `/providers/`、`/providers/{id}` | GET | `provider:list` |
| provider | `POST /providers/`、连接测试 | POST | `provider:create` |
| provider | `PUT /providers/{id}`、`POST /providers/{id}/test` | PUT / POST | `provider:update` |
| provider | `DELETE /providers/{id}` | DELETE | `provider:delete` |
| model | `/models/`、`/models/{id}`、`POST /models/{id}/test` | GET | `model:list` |
| model | `POST /models/` | POST | `model:create` |
| model | `PUT /models/{id}` | PUT | `model:update` |
| model | `DELETE /models/{id}` | DELETE | `model:delete` |
| prompt | `/prompts/`、`/prompts/{id}`、`/prompts/{id}/versions` | GET | `prompt:list` |
| prompt | `POST /prompts/` | POST | `prompt:create` |
| prompt | `PUT /prompts/{id}`、发布、版本回滚 | PUT / POST | `prompt:update` |
| prompt | `DELETE /prompts/{id}`、`DELETE /prompts/{id}/versions/{vid}` | DELETE | `prompt:delete` |
| knowledge | 知识库/文档/分段/检索测试（GET） | GET | `knowledge:list` |
| knowledge | 创建/修改/重试/配置 | POST / PUT | `knowledge:update` |
| knowledge | 知识库/文档删除 | DELETE | `knowledge:delete` |
| tool | `/tools/`、`/tools/{id}`、工具测试 | GET | `tool:list` |
| tool | 创建/启用/禁用 | POST / PUT | `tool:update` |
| tool | `DELETE /tools/{id}` | DELETE | `tool:delete` |
| agent | `/agents/`、`/agents/{id}`、`/agents/{id}/versions`、监控 | GET | `agent:list` |
| agent | 创建/修改/发布/启停 | POST / PUT | `agent:update` |
| agent | 删除、版本回滚 | DELETE / POST | `agent:delete` |

**模块通配码（管理员角色持有，匹配该模块全部权限码）**：
`agent:*`、`model:*`、`prompt:*`、`knowledge:*`、`tool:*`、
`provider:*`、`user:*`、`role:*`、`permission:*`。

**鉴权适用范围（本期）**：
- 全部 10 个已实现模块的受保护接口都要加 `get_current_user` + `require_permission`
  （现状下业务模块 0 鉴权，这是显式的行为变更）；
- 前端已调用但后端未实现的 `/analytics/**`、`/conversations/**`、
  `/dashboard/**`：**本期不处理**（路由不存在）；阶段二实现时按默认规则
  "未登记路由 = 需登录 + 需权限码"（default-deny）执行，届时补入字典。

**固定放行（不校验权限码）**：
- `GET /captcha`（获取验证码）、`POST /captcha`（校验验证码，审查补登）、`POST /auth/login`：登录前置接口；
- 任何接口对 `is_superuser=True` 的用户直接放行；
- **仅 `GET /users/me`** 要求登录即可（操作自身资源豁免）。
  该豁免**仅限读、仅限本人**：`PUT /users/{id}/roles` 等写操作永不豁免，
  `{id}` 为他人时按 `user:update` 校验，防止登录用户自助提权。

## 五、智能助手（阶段二，本期不实现）

仅登记需求边界，待阶段二单独出 PRD：
- Agent 对话运行入口（调用已配置的 model + prompt + knowledge + tool 编排）；
- 对话日志落库（conversation / turns / trace，数据结构 V1 前端类型已定义）；
- 依赖本期 RBAC（调用需鉴权）。

## 六、验收标准（RBAC）

1. 未登录调用受保护接口 → `code=401`（现状保持）；
2. 登录用户无对应权限码调用接口 → `code=403`，`message` 指明缺少的权限码；
   超级管理员（`is_superuser=True`）不受权限码限制，任何接口直接放行；
3. 用户经角色持有匹配权限码（含 `模块:*` 通配）→ 正常访问；
4. 现有前端页面在**管理员账号**下不报错、功能正常（本期后端改动，
   前端不随本 PRD 修改；`code=403` 的前端友好提示属阶段二范围）；
5. 种子数据可演示 403 路径：`init_data.py` 新增一名**非超级管理员**演示账号
   （挂现有 `operator` 角色），登录后访问写接口应得 403；
   pytest 用例覆盖：无权限 403、有权限 200、superuser 放行、
   `PUT /users/{他人}/roles` 无 `user:update` 时 403（防自助提权）。

## 七、附录：方案决策记录

授权共三种可选深度，经需求方确认选择 **A**：

- **A（采纳）接口级强控**：API 声明所需权限码，后端统一拦截，无权限直接 403。改动最大，是真正的 RBAC。
- B 查询型：仅提供"是否有权限"查询 + 前端菜单显隐，后端不拦截。改动小但前端隐藏挡不住直接调接口，形同虚设。
- C 先 B 后 A：折中，但授权能力会长期不完整。

实现方式（供开发参考，不绑定方案）：`core/deps.py` 提供 `require_permission(code)` 依赖工厂，组合 `get_current_user` + 用户角色权限集合匹配，superuser 短路放行。

## 八、需求方确认记录（2026-12-17）

| # | 决定 | 内容 |
|---|------|------|
| 1 | 授权深度 | 方案 A：接口级强控（原文 §七） |
| 2 | 权限码迁移 | §4 字典为唯一权威，`init_data.py` 种子数据与之同步；旧模块通配码保留，冲突以字典为准 |
| 3 | 前端范围 | 本期纯后端改动，`code=403` 前端友好提示不纳入本期（阶段二） |

以上即全部待决问题，文档定稿，进入人工审查。
