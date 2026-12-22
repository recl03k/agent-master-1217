# RBAC 模块后端单元测试报告

- **模块**：`src/modules/rbac/`（授权功能：登录用户对操作/菜单的权限判定）
- **测试日期**：2026-12-22
- **环境**：Python 3.10.10（`.venv`，项目名义 3.13）、pytest 9.0.2、pytest-asyncio 1.3.0（strict 模式，loop_scope=session）、SQLite（临时文件库）
- **测试入口**：`test/test_rbac_module.py`（16 条）；全量回归 `pytest`（`test/` 目录）

## 一、模块测试结果

| 用例 | 结果 |
|------|------|
| test_service_check_superuser_short_circuit | PASSED |
| test_service_check_exact_hit | PASSED |
| test_service_check_missing | PASSED |
| test_service_check_writer_role_exact | PASSED |
| test_service_check_wildcard_hit_and_module_boundary | PASSED |
| test_service_mine_operator | PASSED |
| test_service_menu_visibility | PASSED |
| test_service_wildcard_setup_idempotent | PASSED |
| test_api_mine_operator | PASSED |
| test_api_menu_zeroperm_empty | PASSED |
| test_api_menu_admin_full | PASSED |
| test_api_check_denied_via_none | PASSED |
| test_api_check_superuser_allowed | PASSED |
| test_api_no_token_401 | PASSED |
| test_api_check_missing_param_422 | PASSED |
| test_api_check_wildcard_boundary | PASSED |

**16 / 16 通过**（命令：`.venv/Scripts/pytest.exe test/test_rbac_module.py -v`，耗时 2.41s）。

## 二、全量回归结果

命令：`.venv/Scripts/pytest.exe -v`

```
78 passed, 2 failed
```

| 文件 | 用例 | 结果 | 说明 |
|------|------|------|------|
| test/test_jwt.py | test_my_token | FAILED | **已知基线**：硬编码 token 已过期（CLAUDE.md 登记，不算回归） |
| test/test_file_uploader.py | test_upload | FAILED | **已知基线**：需本地 MinIO（:9000）可用，本机未启动 |

其余 78 条全部通过，包括接口级鉴权回归（`test/test_rbac.py`，27 条：5 条 require_permission 框架级 + 22 条 API 级），确认新增 rbac 路由与既有 `require_permission` 守卫互不干扰。

## 三、结论

- RBAC 授权功能（/rbac/mine、/rbac/mine/menu、/rbac/check）服务层判定语义与接口级鉴权 `require_permission` 完全一致（superuser 短路 → 精确命中 → 模块通配 → 不命中），16 条用例全部通过。
- 通配演示数据（wildcard 用户/角色）采用幂等建数（`_ensure_wildcard_fixture` 先查后插），同 session 重入不产生 IntegrityError（test_service_wildcard_setup_idempotent 钉住）。
- 全量回归无新增失败；2 条失败为环境基线，与本次变更无关。
- 用例与期望的完整定义见 `docs/test/backend/rbac-module-test-cases.md`。
