# RBAC 接口级鉴权 — 实现计划书

> **For agentic workers:** REQUIRED SUB-SKILL: 本计划书为**纯文档交付**（设计定稿 → 双审查 → 提交 → 推送）。代码实现是下一阶段的独立任务，执行者不得在本计划内写任何产品代码。

**Goal:** 交付 RBAC 授权（认证 + 授权）的完整设计文档：概念模型、物理 ER 模型、接口级鉴权规格、种子数据同步规则，作为后续代码实现的唯一设计依据。

**Architecture:** 前后端分离；后端 FastAPI + SQLAlchemy 2.0 异步 + Pydantic v2；授权采用接口级强控（PRD 方案 A）：`require_permission(code)` 依赖工厂组合 `get_current_user` 与用户角色权限集合，通配码 `模块:*` 匹配该模块任意码，superuser 短路放行。

**Tech Stack:** Python（本机 `.venv` 实际 3.10、项目名义 3.13，以 venv 可执行文件为准，见 CLAUDE.md 命令表）、FastAPI、SQLAlchemy 2.0 async、SQLite（本地免 Docker）；UI 为 HTML+CSS 静态原型（本期不新增页面）；文档用 Markdown + Mermaid。

**Spec:** [docs/prd/PROJECT_SPEC_V2.md](../../prd/PROJECT_SPEC_V2.md)（§4 权限码字典、§6 验收标准、§8 需求方确认记录）

## Global Constraints

- 本期**纯后端**：不修改 `app/`（前端）任何文件（PRD §8 决定 3）
- 不新增 alembic 迁移脚本：`init_data.py` 种子数据由 `bootstrap_db.py` 幂等重建路径覆盖（PRD §4）
- 不改造现有 RBAC 数据模型（users/roles/permissions 三表）与 CRUD 接口（PRD §2 非目标）
- 错误契约沿用 `BizException`：HTTP 恒 200，body `{"code": 403, "message": "缺少权限: <权限码>", "data": null}`；401 语义同现状
- commit 单行中文；推送目标 `github` remote（recl03k/agent-master-1217），不动 `origin`（Gitee）；禁止 force push
- 计划书内**不出现产品代码**（类图/ER 用 Mermaid，接口规格用表格）；测试用例以"用例名 + 输入 + 期望"描述，供实现阶段转写

## Review Focus

以下输入/失败模式由 PRD 隐含但无任务测试直接覆盖，实现阶段须补测试钉住（先列在此，归属任务见括号）：

1. 用户持有 `user:list` 但访问 `POST /users/` → 403 且 message 指明缺 `user:create`（T2）
2. 通配匹配：`user:*` 应命中字典内任一 `user:` 前缀码（如 `user:list`、`user:delete`），且**不**命中其他模块码（如 `role:list`，模块边界）（T2）
3. 登录用户 `PUT /users/{本人}/roles` 无 `user:update` → 403（写操作永不豁免，防自助提权）（T2）
4. 用户被停用（`is_active=False`）后持旧 token 调用 → 401。注意：现状 `get_current_user` 已有 is_active 检查（deps.py L32-33 抛 401"账号已被禁用"），本期**保持**该行为、不新增变更（T2）
5. `GET /users/me` 对**任何**登录用户（含 0 权限）返回 200（自身资源只读豁免，已补用例 8）（T2）

---

## 文件结构（本期产物）

| 文件 | 职责 |
|------|------|
| `docs/design/plans/rbac-plan.md` | 本计划书（设计定稿载体） |

**排除项**：`app/docs/11-RBAC接口级鉴权设计.md` **不新建**——设计章节直接落在本计划书的 §T1–T4 正文里，作为唯一设计文档（避免同一设计两处维护）。

任务按"文档里程碑"切分，每个任务交付一个可独立验收的文档单元；最后 T5 走 `rongchuang-review-commit-push` 完成双审查 + 提交 + 推送。

---

### Task 1: 概念模型（类图）

**Files:**
- Modify: `docs/design/plans/rbac-plan.md`（在本文件"设计正文"区追加"一、概念模型"节）

**Interfaces:**
- Consumes: PRD §3 现状基线（User/Role/Permission 三实体现状）
- Produces: 概念类图（实体、属性、关系、基数），供 T2 物理模型展开

- [ ] **Step 1: 绘制 RBAC 概念模型（Mermaid classDiagram，写入本计划书）**

内容要求（只定实体与关系，不写代码）：

```mermaid
classDiagram
  class User {
    username 用户名
    email 邮箱
    hashed_password 密码哈希
    is_active 是否启用
    is_superuser 是否超级管理员
    last_login 最后登录时间
  }
  class Role {
    code 角色编码
    name 角色名称
    description 描述
  }
  class Permission {
    code 权限编码(模块:动作 或 模块:*)
    name 权限名称
    description 描述
  }
  User "N" --> "N" Role : 拥有(user_roles)
  Role "N" --> "N" Permission : 授予(role_permissions)
```

补充三条规则进正文：
1. `user_roles` / `role_permissions` 为纯关联实体（无业务属性，复合主键）
2. 授权判定路径：User →(经角色聚合)→ 权限码集合；`模块:*` 通配码匹配该模块全部 `模块:动作` 码
3. `is_superuser=True` 绕过授权判定（语义由本期首次定义）

- [ ] **Step 2: 验收本任务**

Run: 自查——类图实体/关系/基数与 PRD §3、现有 ORM（`src/modules/{user,role,permission}/model.py`）逐一对照，无遗漏无冲突
Expected: 全部一致，无"待确认"残留

- [ ] **Step 3: 提交里程碑（本地暂存，最终统一在 T5 提交）**

本任务完成后在计划书"变更记录"节追加一行 `T1 概念模型完成`（T5 统一 commit + push，不在里程碑内逐个提交）

---

### Task 2: 物理模型（ER 模型）

**Files:**
- Modify: `docs/design/plans/rbac-plan.md`（追加"二、物理模型"节）

**Interfaces:**
- Consumes: T1 概念类图；`src/core/base_model.py`（id/created_at/updated_at 基类字段）
- Produces: 物理表定义（表、列、类型、索引、外键、复合主键），实现阶段的建库依据

- [ ] **Step 1: 写出物理表定义（Markdown 表格 + Mermaid erDiagram，写入本计划书）**

五张表，逐表列：列名 / 类型 / 约束 / 说明。要点：

- 三张**实体表**（`users`/`roles`/`permissions`）继承基类 `BaseModel`，含字段
  `id`（逻辑类型 BIGINT 自增 PK；SQLite 下经 `with_variant` 落为 INTEGER）、
  `created_at`、`updated_at`
- 两张**关联表**（`user_roles`/`role_permissions`）是纯关联表（SQLAlchemy
  `Table`，不继承 BaseModel）：**无** id/created_at/updated_at，仅两个外键列
  组成复合主键
- `users`：`username VARCHAR(50) UNIQUE`、`email VARCHAR(100) UNIQUE NOT NULL`、`is_active BOOL DEFAULT true`、`is_superuser BOOL DEFAULT false`、`last_login DATETIME NULL`
- `roles`：`code VARCHAR(100) UNIQUE`
- `permissions`：`code VARCHAR(100) UNIQUE`
- `user_roles`：复合主键 `(user_id, role_id)`，FK 均 `ON DELETE CASCADE`
- `role_permissions`：复合主键 `(role_id, permission_id)`，FK 均 `ON DELETE CASCADE`
- 与现状的差异项：无结构差异（PRD 非目标"不改造数据模型"），本任务做的是**定稿记录**而非变更设计——若对照 `chenguang.db` 实际表结构发现出入，必须在此节标注并说明以哪方为准

- [ ] **Step 2: 验收本任务**

Run: 对照 `src/modules/*/model.py` 与 `init_data.py` 的 PERM_DEFS/ROLE_DEFS，逐列核对
Expected: 一致；差异（如有）已标注裁定

- [ ] **Step 3: 追加"三、接口级鉴权规格"（授权核心设计，仍属 T2 文档单元）**

写入内容（规格级，不含实现代码）：

1. **依赖契约**：`require_permission(code)` 依赖工厂
   - 签名语义：`require_permission("user:create")` → 返回当前用户（校验通过）或抛 `BizException(code=403, message="缺少权限: user:create")`
   - 判定顺序：token 无效/过期 → 401；用户不存在/停用 → 401；`is_superuser=True` → 放行；否则 收集 `user.roles[*].permissions[*].code`，`code` 命中集合 或 存在 `模块:*`（模块前缀等于该 code 前缀）→ 放行，否则 403
2. **权限码字典**：直接引用 PRD §4（不复制，注明"以 PRD §4 为唯一权威"），并补 3 条解析规则：
   - 固定放行：`GET /captcha`、`POST /auth/login`（仅需登录或完全开放）
   - 自身资源豁免：**仅 `GET /users/me` 一条路由**需登录即可；
     显式边界：`GET /users/{id}`（含 id=本人）及其子路由 `GET /users/{id}/roles`
     **一律不豁免**，按 `user:list` 校验，无该码 403；
     `PUT /users/{id}/roles` 等写操作永不豁免
   - 鉴权范围：PRD §4 全部 10 模块受保护接口；`/analytics`、`/conversations`、`/dashboard` 路由本期不存在，阶段二按 default-deny
3. **测试用例表**（10 条，实现阶段转写为 pytest；每条：用例名 | 前置 | 输入 | 期望）

   | # | 用例名 | 前置 | 输入 | 期望 |
   |---|--------|------|------|------|
   | 1 | 未登录 401 | 无 token | `GET /users/search` | code=401 |
   | 2 | 无 create 码 403 指明缺码 | 用户持 `user:list`、无 `user:create` | `POST /users/` | code=403, message 指明缺 `user:create` |
   | 3 | 写操作不豁免 | operator（种子 id=2；角色持 9 个 `*:list` 码，不含 `user:update`） | `PUT /users/2/roles` | code=403, message 含 `user:update` |
   | 4 | 有权限 200 | 挂含 `user:update` 角色的用户 | `PUT /users/2/roles` | 200 正常返回 |
   | 5 | superuser 放行 | admin（is_superuser=True） | 任意写接口 | 200 |
   | 6 | 通配命中 | 角色持 `user:*` | `GET /users/search` | 200 |
   | 7 | 通配不跨模块 | 角色仅持 `user:*` | `GET /roles/search`（role:list） | 403 |
   | 8 | /users/me 只读豁免 | 0 权限登录用户 | `GET /users/me` | 200 |
   | 9 | /users/{本人}/roles 不豁免 | 0 权限用户 | `GET /users/{本人id}/roles` | 403（需 user:list） |
   | 10 | 停用用户 401 | `is_active=False` 用户持未过期 token | 任意受保护接口 | code=401（`get_current_user` 现状已有该检查，本期保持） |

- [ ] **Step 4: 验收**

Run: 对照 PRD §6 验收标准逐条勾选 1–5
Expected: 全部有对应规格/用例覆盖

- [ ] **Step 5: 追加"四、UI 设计声明"与"五、种子数据同步规则"**

- UI 设计：声明本期无新页面；RBAC 在现有系统管理页（v9_system.html 原型对应用户/角色/权限管理页）中的体现仅限数据展示，权限勾选/菜单显隐设计归阶段二；给出"现状页面 ↔ 原型文件"对照表（3 行即可）
- 种子数据同步规则（对应 PRD §4 迁移规则 + §6 验收 5）：
  1. `init_data.py` 的 PERM_DEFS 升级为 **PRD §4 字典全集**（细粒度码 + 9 个模块通配码）
  2. 旧码处理：与字典冲突的旧码（如独立存在的 `role:assign` 已保留，属字典内）保留；纯旧码（字典未列者）标注"遗留，随重建清理"
  3. 新增**非超级管理员演示账号**：username=`operator`、email=`operator@example.com`
     （对齐 admin@example.com 惯例；users.email 为 UNIQUE NOT NULL）、密码沿用演示惯例
     `123456`，挂 `operator` 角色；该角色权限 = 只读类（9 个 `*:list` 码，
     即 user/role/permission/provider/model/prompt/knowledge/tool/agent
     各 1 个 `:list`），确保其写接口 403 可演示
  4. admin 角色权限 = 全部 9 个模块通配码（与字典对齐）
  5. 已初始化环境走 `bootstrap_db.py` 备份重建路径生效

- [ ] **Step 6: 验收 + 追加变更记录行 `T2 物理模型/鉴权规格/种子规则完成`**

Run: 对照 PRD §8 三条确认记录（方案 A / 字典为权威 / 前端不动），逐条确认本任务无冲突
Expected: 无冲突

---

### Task 3: 计划书自审（writing-plans Self-Review）

**Files:**
- Modify: `docs/design/plans/rbac-plan.md`

**Interfaces:**
- Consumes: T1/T2 全部设计正文
- Produces: 自查结论（记录在计划书"自查"节），供 T4 双审查参考

- [ ] **Step 1: 按 writing-plans 自审清单过一遍**

5 项：① PRD 覆盖（§4/§6/§8 每节都能指到设计正文对应段落）② 步骤无歧义 ③ 命名/类型一致（权限码拼写全文统一为 PRD §4 写法）④ Review Focus 5 条均已落到测试用例表 ⑤ 篇幅与 PRD 相称（非代码转录）
发现即改，改完在本文件追加"自查：通过"一行

- [ ] **Step 2: 追加变更记录行 `T3 自审完成`**

---

### Task 4: 并行双审查（rongchuang-review-commit-push 第 1 步）

**Files:**
- Modify: `docs/design/plans/rbac-plan.md`（仅当审查发现需修复处）

**Interfaces:**
- Consumes: T3 自审结论
- Produces: 双审查结论 + 用户"通过"确认（硬门槛）

- [ ] **Step 1: 同一条消息并发发起两个 Agent 调用**

  1. **AI-Review-Agent**：独立视角审查 rbac-plan.md——对照 PRD §4/§6/§8 与源码（`src/core/deps.py`、`src/modules/{user,role,permission}/model.py`、`init_data.py`），核查正确性/一致性/可执行性，出问题清单
  2. **My-Review-Agent**：生成"摘要 + 按 PRD §6 验收标准逐条核对清单"，交用户自查

- [ ] **Step 2: 汇总两边结论 + 用户自查结果**

有问题 → 修复 → 由 AI-Review-Agent 对改动部分复验 → **用户明确确认"审查通过"后才进 Task 5（硬门槛，不得跳步）**

---

### Task 5: 提交 + 推送（rongchuang-review-commit-push 第 2/3 步）

**Interfaces:**
- Consumes: Task 4 的通过确认、用户指定的 commit 消息、用户确认的提交文件清单
- Produces: 本地 commit + `github` remote 推送成功回执

- [ ] **Step 1: 与用户确认提交范围（默认：`docs/design/plans/rbac-plan.md`，另询问是否含其他 T5 前产生的文档）与 commit 消息（未给则询问，不编造）**

- [ ] **Step 2: 本地提交**

Run: `git add <清单> && git commit -m "<用户指定消息>"`
Expected: 回显 commit hash 与 diffstat

- [ ] **Step 3: 推送远程**

Run: `git push github master`（非 master 分支先确认目标分支；失败先诊断凭据/网络/分支保护，**禁止 force push**；不动 origin/Gitee）
Expected: 推送成功，回报 `旧hash..新hash master -> master`

---

## 设计正文

### 一、概念模型（T1）

RBAC 概念类图（只定实体、关系与基数；物理列定义见"二、物理模型"）：

```mermaid
classDiagram
  class User {
    username 用户名
    email 邮箱
    hashed_password 密码哈希
    is_active 是否启用
    is_superuser 是否超级管理员
    last_login 最后登录时间
  }
  class Role {
    code 角色编码
    name 角色名称
    description 描述
  }
  class Permission {
    code 权限编码(模块:动作 或 模块:*)
    name 权限名称
    description 描述
  }
  User "N" --> "N" Role : 拥有(user_roles)
  Role "N" --> "N" Permission : 授予(role_permissions)
```

三条规则：

1. `user_roles` / `role_permissions` 为纯关联实体（无业务属性，复合主键）
2. 授权判定路径：User →(经角色聚合)→ 权限码集合；`模块:*` 通配码匹配该模块全部 `模块:动作` 码
3. `is_superuser=True` 绕过授权判定（语义由本期首次定义）

与 PRD §3 现状基线及现有 ORM（`src/modules/{user,role,permission}/model.py`）逐一对照，实体、属性、关系与基数全部一致，无遗漏无冲突（User 六属性、Role/Permission 三属性、两张关联表均为 N:N 复合主键）。

---

### 二、物理模型（T2）

**定稿记录声明**：本期非目标为"不改造 RBAC 数据模型"，本节做的是对现状的定稿记录而非变更设计。已对照 `src/modules/{user,role,permission}/model.py`、`src/core/base_model.py` 与 `chenguang.db` 实际表结构核对：**无结构差异**，本节即为现状。

Mermaid 物理 ER：

```mermaid
erDiagram
  users {
    INTEGER id PK "自增主键"
    VARCHAR username "唯一"
    VARCHAR email "唯一, 非空"
    VARCHAR hashed_password
    BOOLEAN is_active "默认 true"
    BOOLEAN is_superuser "默认 false"
    DATETIME last_login "可空"
    DATETIME created_at
    DATETIME updated_at
  }
  roles {
    INTEGER id PK
    VARCHAR code "唯一"
    VARCHAR name
    VARCHAR description "可空"
    DATETIME created_at
    DATETIME updated_at
  }
  permissions {
    INTEGER id PK
    VARCHAR code "唯一"
    VARCHAR name
    VARCHAR description "可空"
    DATETIME created_at
    DATETIME updated_at
  }
  user_roles {
    INTEGER user_id PK FK "ON DELETE CASCADE"
    INTEGER role_id PK FK "ON DELETE CASCADE"
  }
  role_permissions {
    INTEGER role_id PK FK "ON DELETE CASCADE"
    INTEGER permission_id PK FK "ON DELETE CASCADE"
  }
  users ||--o{ user_roles : "拥有"
  roles ||--o{ user_roles : "被授予"
  roles ||--o{ role_permissions : "持有"
  permissions ||--o{ role_permissions : "授权给"
```

逐表列定义（实体表继承基类 `BaseModel`：`id` 逻辑类型 BIGINT 自增 PK，SQLite 下经 `with_variant` 落为 INTEGER，并含 `created_at`、`updated_at`；关联表为 SQLAlchemy `Table`，不继承 `BaseModel`，**无** id/时间戳，仅两个外键列组成复合主键）：

**users**（实体表）：

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT(SQLite→INTEGER) | PK, 自增 | 基类字段 |
| username | VARCHAR(50) | UNIQUE | 用户名 |
| email | VARCHAR(100) | UNIQUE, NOT NULL | 邮箱 |
| hashed_password | VARCHAR(255) | | 密码哈希 |
| is_active | BOOL | 默认 true | 是否启用 |
| is_superuser | BOOL | 默认 false | 是否超级管理员 |
| last_login | DATETIME | NULL | 最后登录时间 |
| created_at / updated_at | DATETIME | | 基类字段 |

**roles**（实体表）：

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT(SQLite→INTEGER) | PK, 自增 | 基类字段 |
| code | VARCHAR(100) | UNIQUE | 角色编码 |
| name | VARCHAR(100) | | 角色名称 |
| description | VARCHAR(200) | NULL | 角色描述 |
| created_at / updated_at | DATETIME | | 基类字段 |

**permissions**（实体表）：

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | BIGINT(SQLite→INTEGER) | PK, 自增 | 基类字段 |
| code | VARCHAR(100) | UNIQUE | 权限编码（模块:动作 或 模块:*） |
| name | VARCHAR(100) | | 权限名称 |
| description | VARCHAR(200) | NULL | 权限描述 |
| created_at / updated_at | DATETIME | | 基类字段 |

**user_roles**（纯关联表，无 id/时间戳）：

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| user_id | BIGINT(SQLite→INTEGER) | FK→users.id, ON DELETE CASCADE, 复合 PK 左列 | |
| role_id | BIGINT(SQLite→INTEGER) | FK→roles.id, ON DELETE CASCADE, 复合 PK 右列 | |

**role_permissions**（纯关联表，无 id/时间戳）：

| 列名 | 类型 | 约束 | 说明 |
|------|------|------|------|
| role_id | BIGINT(SQLite→INTEGER) | FK→roles.id, ON DELETE CASCADE, 复合 PK 左列 | |
| permission_id | BIGINT(SQLite→INTEGER) | FK→permissions.id, ON DELETE CASCADE, 复合 PK 右列 | |

核对结论：与 `src/modules/*/model.py` 逐列核对一致；`init_data.py` 的 PERM_DEFS/ROLE_DEFS 与字典对齐（`role:assign` 属字典内保留码的说明见第五节第 2 条旧码处理）；与 `chenguang.db` 实际结构无出入。

---

### 三、接口级鉴权规格（T2，授权核心设计）

#### 1. 依赖契约：`require_permission(code)` 依赖工厂

- 签名语义：`require_permission("user:create")` → 校验通过返回当前用户；不通过抛 `BizException(code=403, message="缺少权限: user:create")`（HTTP 恒 200，body `{"code": 403, "message": "缺少权限: <权限码>", "data": null}`；401 语义同现状）
- 判定顺序：
  1. token 无效/过期 → 401
  2. 用户不存在 / 已停用（`is_active=False`，现状 `get_current_user` 已检查，本期保持）→ 401
  3. `is_superuser=True` → 直接放行（短路）
  4. 否则收集 `user.roles[*].permissions[*].code` 集合：
     - 目标码 `code` 命中集合 → 放行；或
     - 集合中存在通配码 `模块:*`，且该模块前缀等于 `code` 的模块前缀（`code.split(":")[0]`，模块边界，`user:*` 不命中 `role:*` 码）→ 放行；
     - 均不命中 → 403，message 指明缺失的目标码

#### 2. 权限码字典

直接引用 PRD §4（**以 PRD §4 为唯一权威**，本计划书不复制），补充 3 条解析规则：

- **固定放行**：`GET /captcha`、`POST /auth/login` 仅登录或完全开放，不校验权限码
- **自身资源豁免**：**仅 `GET /users/me` 一条路由**需登录即可；显式边界——`GET /users/{id}`（含 id=本人）及其子路由 `GET /users/{id}/roles` **一律不豁免**，按 `user:list` 校验，无该码 403；`PUT /users/{id}/roles` 等写操作永不豁免（防自助提权）
- **鉴权范围**：PRD §4 全部 10 模块受保护接口加挂 `get_current_user` + `require_permission` 两级依赖；`/analytics`、`/conversations`、`/dashboard` 路由本期不存在，阶段二实现时按 default-deny

#### 3. 测试用例表（实现阶段转写为 pytest；用例名 | 前置 | 输入 | 期望）

| # | 用例名 | 前置 | 输入 | 期望 |
|---|--------|------|------|------|
| 1 | 未登录 401 | 无 token | `GET /users/search` | code=401 |
| 2 | 无 create 码 403 指明缺码 | 用户持 `user:list`、无 `user:create` | `POST /users/` | code=403, message 指明缺 `user:create` |
| 3 | 写操作不豁免 | operator（种子 id=2；角色持 9 个 `*:list` 码，不含 `user:update`） | `PUT /users/2/roles` | code=403, message 含 `user:update` |
| 4 | 有权限 200 | 挂含 `user:update` 角色的用户 | `PUT /users/2/roles` | 200 正常返回 |
| 5 | superuser 放行 | admin（is_superuser=True） | 任意写接口 | 200 |
| 6 | 通配命中 | 角色持 `user:*` | `GET /users/search` | 200 |
| 7 | 通配不跨模块 | 角色仅持 `user:*` | `GET /roles/search`（需 role:list） | 403 |
| 8 | /users/me 只读豁免 | 0 权限登录用户 | `GET /users/me` | 200 |
| 9 | /users/{本人}/roles 不豁免 | 0 权限用户 | `GET /users/{本人id}/roles` | 403（需 user:list） |
| 10 | 停用用户 401 | `is_active=False` 用户持未过期 token | 任意受保护接口 | code=401（`get_current_user` 现状已有该检查，本期保持） |

对照 PRD §6 验收 1–5：1→用例 1；2→用例 2/3/4 + 判定顺序 + superuser 短路（用例 5）；3→用例 6/7；4→现有前端在 admin 账号下全码/通配码均命中，200 不变；5→种子规则（第五节）+ 用例 3。全部有对应规格/用例覆盖。

---

### 四、UI 设计声明（T2）

本期**无新页面**；RBAC 在现有系统管理页中的体现仅限数据展示，权限勾选/菜单显隐设计归阶段二。

现状页面 ↔ 原型文件对照（3 行）：

| 现状页面 | 原型文件 | RBAC 体现 |
|------|------|------|
| 用户管理 | `docs/ui/v9_system.html` | 用户/角色列表数据展示 |
| 角色管理 | `docs/ui/v9_system.html` | 角色-权限分配数据展示 |
| 权限管理 | `docs/ui/v9_system.html` | 权限码字典数据展示 |

---

### 五、种子数据同步规则（T2，对应 PRD §4 迁移规则 + §6 验收 5）

1. `init_data.py` 的 PERM_DEFS 升级为 **PRD §4 字典全集**（细粒度码 + 9 个模块通配码）
2. 旧码处理：与字典冲突的旧码（如独立存在的 `role:assign`）保留，属字典内；纯旧码（字典未列者）标注"遗留，随重建清理"
3. 新增**非超级管理员演示账号**：username=`operator`、email=`operator@example.com`（对齐 admin@example.com 惯例；users.email 为 UNIQUE NOT NULL）、密码沿用演示惯例 `123456`，挂 `operator` 角色；该角色权限 = 只读类 9 个 `*:list` 码（user/role/permission/provider/model/prompt/knowledge/tool/agent 各 1 个 `:list`），确保其写接口 403 可演示
4. admin 角色权限 = 全部 9 个模块通配码（与字典对齐）
5. 已初始化环境走 `bootstrap_db.py` 备份重建路径生效

对照 PRD §8 三条确认记录（方案 A / 字典为权威 / 前端不动）：本节规格无冲突——强控为方案 A，字典权威指向 PRD §4，UI 与前端不动已声明。

---

### 六、自查（T3）

按 writing-plans 自审清单 5 项过审：

1. **PRD 覆盖**：§4 字典 → 第三节"权限码字典（以 PRD §4 为唯一权威）"+ 3 条解析规则；§6 验收 1–5 → 用例表后"对照 PRD §6 验收 1–5"段逐条指认；§8 三条确认记录 → 第五节末段逐条确认无冲突
2. **步骤无歧义**：T1–T4 每步均有 Run/Expected 或明确核对对象，实现阶段可直接转写
3. **命名/类型一致**：权限码拼写全文统一为 PRD §4 写法（`user:list`、`role:assign`、`模块:*` 等）；表列类型与 ORM/物理库一致
4. **Review Focus 5 条落位**：1→用例 2；2→用例 6/7；3→用例 3/9；4→用例 10（保持现状行为已注明）；5→用例 8
5. **篇幅与 PRD 相称**：设计正文为规格级（表格 + Mermaid + 判定顺序），无产品代码转录

**自查：通过**

## 后续（不在本计划）

代码实现（`require_permission` 落地、10 模块接口挂鉴权、pytest 转写）另立 `rbac-implementation-plan`，届时按 writing-plans 常规任务粒度（TDD）拆解，并以本计划书的"三、接口级鉴权规格"为设计依据。

---

## 变更记录

- T1 概念模型完成
- T2 物理模型/鉴权规格/种子规则完成
- T3 自审完成
