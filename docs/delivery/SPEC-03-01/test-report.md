# SPEC-03-01 测试报告（基础数据与供应商）

| 项目 | 内容 |
| --- | --- |
| 任务号 | `SPEC-03-01` |
| Revision | 13 |
| Spec | `SPEC-03-base-data-and-suppliers` |
| 阶段 | QA 测试与发布准备（前端汇率用例确定性交互改造与证据补齐复测） |
| 角色 | QA（受开发经理管理） |
| 日期 | 2026-12-13 |
| 依据需求 | `docs/delivery/SPEC-03-01/requirements.md`（SHA-256 `3bac93e3…f9120f`，以任务契约为准） |
| 依据设计 | `docs/delivery/SPEC-03-01/design.md`（SHA-256 `df0051ae…a9f947`，以任务契约为准） |
| 代码审查 | `docs/delivery/SPEC-03-01/code-review.md`（revision 7，结论 `PASS`） |

> 本报告只记录独立测试结果、缺陷与风险，给出测试结论和 go/no-go **建议**，不决定是否上线；不修改生产代码、迁移、页面、需求或设计。

## 1. 测试环境与提交

### 1.1 代码与提交

- 仓库工作区：`/Users/apple/.codex/worktrees/SPEC-03-01/caigou`。
- 分支：`task/SPEC-03-01`。
- 被判测的 head 提交：`9a9595c chore(spec-03): prepare QA test and release readiness`。
- 判测代码提交：`a0c3f4a docs(base): approve reworked concurrency locking`。
  - `git diff --stat a0c3f4a HEAD` 仅显示 `docs/tasks/SPEC-03-01-base-data-suppliers.md`（任务契约）变化，**没有任何 `backend/`、`frontend/`、迁移或配置代码变化**，因此 `9a9595c` 上的被测代码与 `a0c3f4a` 完全一致。
- 关键实现提交：后端 `c733237`、前端 `e04e724`、并发修复 `71b7fa5`、TL 复审通过 `a0c3f4a`。
- 工作区状态：仅 `docs/delivery/SPEC-03-01/manifest.toml` 存在任务编排元数据变更（QA 未编辑该文件），无生产代码或测试代码的工作区改动。

**Revision 9 追加（前端测试稳定性返工复测，2026-12-13）**

- 被判测的 head 提交：`3317755 chore(spec-03): prepare frontend test stabilization`。
- 本次被测代码与 revision 8 的判测代码一致：`git diff --stat 9a9595c HEAD` 仅涉及 `docs/delivery/SPEC-03-01/{approvals,manifest,release,test-report}` 与任务契约 `docs/tasks/SPEC-03-01-base-data-suppliers.md`，**`backend/`、`frontend/`、迁移或生产代码无变化**。
- 本次唯一代码类改动为 `frontend/src/app/pages/FxRatesPage.test.tsx` 的 `selectOption` 辅助函数，已随测试修复提交 `a91e48370d2a46f2676aeea86708b2099e45d09d`（`test(base): stabilize FX rate select interaction`）发布；未改动 `FxRatesPage.tsx` 或任何生产代码。
- 该提交仅修改 `frontend/src/app/pages/FxRatesPage.test.tsx`、`docs/delivery/SPEC-03-01/test-report.md`、`docs/delivery/SPEC-03-01/release.md` 与 `docs/delivery/SPEC-03-01/manifest.toml`（`git show --stat a91e483`：4 文件、+102/-17）；发布后工作区干净，仅保留 bridge 编排对 `manifest.toml` 的元数据改动。

### 1.2 运行环境

| 项 | 值 |
| --- | --- |
| 操作系统 | macOS（darwin 27.2.0） |
| Python | 3.12（主仓库已安装依赖的虚拟环境） |
| 后端框架 | FastAPI + SQLAlchemy 2.0 async + asyncpg + Alembic |
| 测试数据库 | PostgreSQL（`postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test`，库名以 `_test` 结尾） |
| Node.js | v24.11.0（满足 frontend `engines.node >= 22.12.0`） |
| pnpm | 10.28.2 |
| 前端框架 | React 19 + Vite 7 + antd 6 + TanStack Query + Vitest 3 |

### 1.3 环境说明与等价执行方式

- 本 worktree 的 `backend/.venv` 为空，直接 `uv sync --offline --frozen` 因本机缓存缺少部分包（如 `mypy`）失败。本次使用**主仓库已安装依赖的虚拟环境**以 `uv run --directory /Users/apple/code/caigou/backend --no-sync …` 运行，被测源码与测试均为本 worktree 的绝对路径（`pytest` 的 `pythonpath = ["src"]` 以 worktree `pyproject.toml` 为根加载 worktree 源码）。未修改任何依赖版本或 lockfile。
- 本机 `pnpm` 的 corepack shim 指向缺失的 `…/pnpm/12.29.0/bin/pnpm.cjs`，直接 `pnpm` 报 `MODULE_NOT_FOUND`。本次改为用 Node 直接执行已缓存的同一版本 `…/corepack/v1/pnpm/10.28.2/bin/pnpm.cjs`，并在 `cwd=frontend` 下执行 `package.json` 中的**同一脚本**（`lint`/`typecheck`/`test`/`build`），未修改脚本或依赖。
- 测试库连接已实测可用（`select 1` 返回 1）；全部集成/并发用例使用真实 PostgreSQL，未连接或修改任何生产数据库。

## 2. 测试范围

### 2.1 测试层次与方法

| 层次 | 范围 | 方法 |
| --- | --- | --- |
| 后端单元 | 值对象、状态枚举、权限注册、导入行校验、联系人匹配键、十进制解析、组织范围 | pytest（`backend/tests/unit`） |
| 后端集成 | 迁移升级/回退、唯一/CHECK/主联系人部分唯一索引、导入首次/重复/并发/回滚、陈旧快照、联系人 current 标记、种子双跑、基础数据乐观锁并发 | pytest + 真实 PostgreSQL（`backend/tests/integration`） |
| 后端 API | 供应商列表/详情/导入、基础数据 CRUD/启停、汇率查询/登记、403/404/409/422/428、problem+json、ETag/If-Match、分页排序 | httpx ASGITransport（`backend/tests/api`） |
| 前端 | 页面渲染、动作门禁与路由守卫、状态文字、导入 422 逐行错误、十进制字符串、If-Match、409 冲突刷新、组织参数不外发 | Vitest + Testing Library + MSW（`frontend/src/**/*.test.*`） |
| 发布演练 | 迁移 `upgrade head`/`downgrade 0002`/再升级、`bootstrap_iam`、`seed_dev`、`seed_base_data` 双跑与生产拒绝、前端构建 | 本地真实 PostgreSQL + CLI（dry-run） |

### 2.2 不在本轮测试范围

- 真实浏览器 + 真实后端端到端联调：前端用例基于 MSW 夹具，未启动真实浏览器访问真实后端。
- 真实生产部署、生产库迁移、DNS/证书/配置变更：本轮固定 `dry-run`，禁止执行。
- 下游业务（采购申请、询价、报价、授标、订单、验收）与跨 Spec 行为：不在本 Spec 范围。

### 2.3 重点验证项

供应商导入（成功、重复、结构错误零写入、422 逐行错误）；供应商状态文字与风险、组织参数不可覆盖；基础数据编码/组织范围/停用识别；基础数据编辑与启停并发锁（恰好一个成功、失败方 409、版本只 +1、无业务审计）；汇率十进制字符串精度、无附件、重复登记；未授权 403/404、入口隐藏与拒绝审计；前端路由守卫、动作按钮、problem+json 展示、409 刷新。

## 3. 验收标准覆盖

下表基于实际测试文件与本次实跑结果。`覆盖` 表示有自动化断言证据；跨 Spec 项记为 `N/A`。

| AC | 验收点 | 主要自动化证据 | 结论 |
| --- | --- | --- | --- |
| AC-01 供应商首次导入成功 | `imported=1`、`updated=0`、可按 `externalId` 查询、联系人/同步时间可查 | `backend/tests/api/test_suppliers.py::test_import_first_time_and_detail`；`backend/tests/integration/test_supplier_import.py::test_first_import_persists_supplier_and_contacts`；`frontend/src/app/pages/SupplierImportPage.test.tsx`（成功计数） | 覆盖 |
| AC-02 重复导入幂等 | 不重复建行、快照更新、`imported=0`、`updated=1`、联系人数量不增 | `test_suppliers.py::test_import_repeat_is_idempotent`；`test_supplier_import.py::test_repeat_import_keeps_single_supplier` | 覆盖 |
| AC-03 结构错误整批回滚 | 422 含逐行错误、整批零写入、修正后可成功 | `test_suppliers.py::test_import_structural_error_writes_nothing`；`test_supplier_import.py::test_structural_error_writes_nothing`；`backend/tests/unit/test_base_import_validation.py`；`SupplierImportPage.test.tsx`（422 逐行错误 + 整批未写入） | 覆盖 |
| AC-04 停用/黑名单风险可见 | 记录保留、状态可筛选、页面文字表达风险 | `test_suppliers.py::test_list_filters_status_and_keyword`；`frontend/src/shared/domain/supplierStatus.ts` 与 `SupplierListPage.test.tsx`（“启用/停用/黑名单”文字） | 覆盖（“历史业务记录保留快照”属下游 Spec，N/A） |
| AC-05 基础数据编码稳定与停用可识别 | 编码唯一、停用可识别、默认只返回启用项、精度字段可读 | `test_base_data.py::test_category_crud_and_duplicate_code`、`test_activate_deactivate_and_status_listing`；`backend/tests/integration/test_base_constraints.py`；`BaseDataPage.test.tsx`（默认 ACTIVE / 切换 ALL） | 覆盖（“已被历史单据引用仍显示”属下游 Spec，N/A） |
| AC-06 汇率精度不失真 | 输入/返回在 10 位精度内一致、日期与来源原样、非正数/缺日期/缺来源 422、无附件 | `test_fx_rates.py::test_register_and_query_fx_rate`、`test_invalid_rate_requests_return_422`、`test_attachment_id_is_rejected`；`backend/tests/unit/test_base_values.py`（十进制解析/格式化）；`FxRatesPage.test.tsx`（字符串、指数记法拦截、无附件控件） | 覆盖 |
| AC-07 组织隔离与客户端不可扩大范围 | 组织 A 看不到/改不了 B、显式越权 `orgId` 403、SQL 层过滤 | `test_base_data.py::test_org_scope_filters_and_override_rejected`、`test_cross_org_detail_returns_404_and_audits`、`test_global_types_reject_org_param_and_validate_fields`；`test_suppliers.py::test_suppliers_reject_org_params_and_require_permission` | 覆盖 |
| AC-08 未授权访问 403 + 入口隐藏 + 审计 | 403 problem+json、审计 actor/action/reason、页面不显示入口 | `test_base_data.py::test_manage_permission_is_required`；`test_suppliers.py::test_suppliers_reject_org_params_and_require_permission`、`test_import_requires_permission`；`frontend/src/app/auth/RequireAction.test.tsx` 与各页面隐藏按钮用例 | 覆盖 |
| AC-09 并发与重复提交安全 | 同 `externalId` 并发后仅一行、无重复联系人、重复批次不新增 | `test_supplier_import.py::test_concurrent_import_same_external_id`；`test_suppliers.py::test_import_repeat_is_idempotent`、`test_import_stale_snapshot_is_skipped` | 覆盖 |

### 3.1 基础数据乐观锁并发（设计要求 §5.2，独立于 AC-09）

| 用例 | 断言 | 结果 |
| --- | --- | --- |
| 并发编辑 | 恰好一个成功、一个 `VersionConflictError`；冲突方 `current.version == 2` 且为成功方值；最终 `version == 2`；`BASE_DATA_UPDATED` 审计恰好 1 条 | 通过 |
| 并发启停 | 恰好一个成功、一个冲突；最终 `version == 2`、`status == INACTIVE`；`BASE_DATA_STATUS_CHANGED` 审计恰好 1 条 | 通过 |
| 越权编辑 | 返回 `ResourceNotFoundError(out_of_scope=True)`；版本/内容不变、无业务审计 | 通过 |

证据：`backend/tests/integration/test_base_concurrency.py`（真实 PostgreSQL，两个独立 `AsyncSession` + 第三方连接持锁并用 `pg_locks` 确认两个写请求已阻塞）。

## 4. 自动化与回归结果

### 4.1 后端门禁（本次独立实跑）

| 命令（等价于 `cd backend && …`） | 结果 |
| --- | --- |
| `uv run --directory /Users/apple/code/caigou/backend --no-sync ruff check <worktree>/backend/src <worktree>/backend/tests` | `All checks passed!` |
| `uv run --directory /Users/apple/code/caigou/backend --no-sync mypy --config-file <worktree>/backend/pyproject.toml <worktree>/backend/src` | `Success: no issues found in 46 source files` |
| `uv run --directory /Users/apple/code/caigou/backend --no-sync --env-file /tmp/caigou_spec03_test.env pytest -q <worktree>/backend/tests` | 收集 216 个用例，全部通过（进度 216 个 `.`，退出码 0）；仅 1 条既有 Starlette/httpx 弃用警告 |

按文件收集计数（合计 216）：`test_base_data` 7、`test_fx_rates` 13、`test_iam_audit` 8、`test_iam_users` 22、`test_me` 11、`test_suppliers` 8、`test_base_concurrency` 3、`test_base_constraints` 4、`test_base_migration` 1、`test_base_seed` 3、`test_bootstrap_iam` 3、`test_migrations` 1、`test_seed_dev` 4、`test_supplier_import` 7、`test_health` 5、`test_auth_providers` 45、`test_base_import_validation` 8、`test_base_permissions` 6、`test_base_values` 18、`test_permissions` 23、`test_scope_policy` 14、`test_security_audit` 2。

### 4.2 后端专项复跑

| 命令 | 结果 |
| --- | --- |
| `pytest -q` 指定 `test_base_concurrency.py`、`test_supplier_import.py`、`test_suppliers.py`、`test_base_data.py`、`test_fx_rates.py` | 38 个用例全部通过（进度 38 个 `.`，退出码 0） |

其中 `test_base_concurrency.py` 单独覆盖“恰好一个成功、失败方 409 语义冲突、版本只 +1、无业务审计”，与 TL 复审的 `3 passed` 一致。

### 4.3 前端门禁（本次独立实跑）

以 Node 直接执行缓存 pnpm 10.28.2 的等价脚本，`cwd=frontend`：

| 脚本 | 结果 |
| --- | --- |
| `pnpm lint`（`eslint .`） | 通过，退出码 0，无错误输出 |
| `pnpm typecheck`（`tsc -b`） | 通过，退出码 0 |
| `pnpm test`（`vitest run`） | 通过：**26 个测试文件、156 个测试全部通过**，耗时约 23.8s |
| `pnpm build`（`tsc -b && vite build`） | 通过，退出码 0；`dist/assets/index-*.js` 约 1481.56 kB（gzip 472.94 kB），仅保留 Vite 单 chunk >500 kB 的体积提示 |

> 上表为 revision 8 的历史门禁结果。Revision 9 在修复 `FxRatesPage.test.tsx` 后重新执行了全部四项前端门禁，结果见 §7，仍为 26 个测试文件/156 个测试全绿。

关键前端用例（节选）：供应商状态文字非仅颜色、仅有 `supplier:read` 时隐藏导入按钮、导入成功计数、422 逐行错误与“整批未写入”提示、汇率以字符串原样展示且无附件控件、非法汇率（指数记法）客户端拦截、登记请求 `rate` 为字符串且不含 `attachmentId`、基础数据默认 `ACTIVE`/切换 `ALL`、编辑携带 `If-Match`、409 版本冲突重新拉取详情刷新表单、`RequireAction` 路由守卫、动作菜单按 `allowedActions` 过滤、组织参数不外发。

### 4.4 回归范围

- 后端全量（216）包含 SPEC-02 IAM（`/me`、IAM 用户、范围策略、安全审计）、基础迁移与种子基线用例，全部通过，**未观察到对既有 SPEC-00/01/02 行为的回归**。
- 前端全量（156）包含既有登录/回调/会话、IAM 用户页、健康页、API client、problem 展示等基线用例，全部通过，**未见前端回归**。

### 4.5 警告与非致命噪声（不影响结论）

- 后端：`StarletteDeprecationWarning: Using 'httpx' with 'starlette.testclient' is deprecated`（既有依赖弃用提示，非本 Spec 引入）。
- 前端测试：jsdom 在 antd 弹层测量滚动条时打印 `window.getComputedStyle` 未实现的 stderr 噪声（用例仍全部通过），属测试环境噪声。
- 前端构建：单 chunk 体积 >500 kB 提示（antd 全量打包），不阻塞门禁。

## 5. 缺陷与风险

### 5.1 缺陷清单

| 编号 | 严重级别 | 描述 | 复现步骤 | 状态 |
| --- | --- | --- | --- | --- |
| — | — | 本次独立测试未发现 `BLOCKER` 或 `MAJOR` 缺陷 | — | — |

首次 TL 审查遗漏的基础数据并发丢失更新已在 `71b7fa5` 修复；本次在真实 PostgreSQL 上复跑并发编辑/启停/越权用例均通过（恰好一个成功、失败方冲突、版本只 +1、无业务审计），**当前代码不存在该缺陷**。

### 5.2 已知 MINOR/NIT（来自 TL 复审，不影响通过）

- **MINOR-1（测试同步判据）**：`backend/tests/integration/test_base_concurrency.py` 的 `_wait_for_blocked_writers` 统计全库 `pg_locks WHERE NOT granted`，未按 database/relation/目标 PID 过滤。在独立 `_test` 库且串行执行时本次实跑稳定通过；若测试库并发存在其他未授予锁，可能弱化“两个写请求均已阻塞”的同步强度。建议后续按目标行或写进程 PID 过滤。
- **NIT-1**：`service.py` 冲突分支使用的 `_base_row_after_write` 名不副实（实际读取未写入的当前快照），逻辑正确，建议改名。
- **NIT-2**：`lock_base_entity` 的“先做对象级范围检查再加锁”仅靠 docstring 约束，类型层未强制。

### 5.3 未覆盖项与残余风险

1. 无真实浏览器 + 真实后端端到端联调；前端页面测试基于 MSW 夹具，后端若偏离契约不会被前端测试发现。建议合并前由经理/QA 做一次本地真实联调（导入、403、409、422）。
2. 无“真实并发 → HTTP 409”单一端到端用例：并发用例在 service 层断言冲突，API 层 409/`currentVersion` 由非并发用例覆盖，二者拼接证明契约。
3. 基础数据并发用例仅直接覆盖组织归属类型 `categories`；`uoms`/`currencies` 走同一代码路径（仅跳过组织检查），未单独做真实并发用例。
4. 并发正确性依赖 PostgreSQL `READ COMMITTED`；若未来改为 `REPEATABLE READ`，被阻塞的锁定读取可能以序列化失败中止，需要重试或条件更新。
5. 导入为整批单事务，1000 行上限内会持有较多行锁；当前规模符合需求，超大数据量需另行评估分批。
6. `If-Match` 由响应体 `version` 组装、与 `ETag` 隐式等价；当前服务端同源，如未来弱 ETag 或版本语义变化，前后端需同步。
7. 基础数据响应 `exclude_none` 与供应商显式 `null` 风格不同；前端已兼容，契约文档应注明“缺省即 null”。
8. 发布后工作区仅剩任务编排对 `manifest.toml` 的元数据改动（属 bridge 编排元数据，非 QA 写入）；合并前需由经理核对内容与审批绑定。
9. 环境可用性：本机 `pnpm` corepack shim 指向缺失版本，需用缓存 `10.28.2` 直接执行；CI 若独立安装不受影响，但本机复跑需注意。

## 6. 结论与建议

- **测试结论：通过（PASS）**。在 `9a9595c`（被判测代码与 `a0c3f4a` 一致）上独立复跑后端全量 216、前端 26 文件/156 用例、Ruff、严格 mypy（46 文件）与前端四门禁全部通过；AC-01～AC-09 均有自动化证据；基础数据编辑/启停并发锁、供应商导入并发幂等、组织越权、汇率精度均按设计通过。
- **缺陷结论**：无 `BLOCKER`/`MAJOR`；仅存 TL 已记录的 MINOR/NIT 与上述残余风险，不构成阻塞。
- **go/no-go 建议：go（建议上线）**，但**本建议不是上线决定**：
  - 建议经理在取得用户 `批准上线` 后，按 `release.md` 执行 `dry-run` 与合并流程。
  - 合并/上线前建议补充一次本地真实前后端联调（导入、403、409、422），并确认工作区 `manifest.toml` 元数据来源与审批绑定一致。
  - 生产真实部署、生产库迁移与真实回滚不在本轮授权范围，需另行明确授权。

**Revision 9 补充结论**：PR #6 的 `frontend` CI 在 push `6b52a6c` 后两次因 `FxRatesPage` 下拉测试的 `aria-expanded` 时序失败。本次仅修复该测试交互（见 §7），复测后端未变、前端 26 文件/156 用例连续稳定通过。**测试结论仍为通过（PASS）**；前端测试稳定性问题已消除，未发现新的功能缺陷。`release` 审批此前已按制度失效，需在本次测试产物更新后重新审批。

## 7. Revision 9：前端测试稳定性修复与复测

### 7.1 CI 失败现象

- 触发提交：PR #6 在 push `6b52a6c chore(spec-03): record release approval`（仅发布审批元数据）后，`frontend` CI 连续两次失败。
- 失败文件：`frontend/src/app/pages/FxRatesPage.test.tsx`。
- 失败用例：
  - `非法汇率（指数记法）被客户端拦截，不发送请求`
  - `登记请求的 rate 为字符串且不包含 attachmentId`
- 失败断言：`expect(combobox).toHaveAttribute('aria-expanded', 'true')`；实际 `aria-expanded="false"`，等待后 antd Select 仍未展开。
- 该文件此前在本地和首次 CI 均通过，说明是测试交互时序不稳定，而非产品断言失效。

### 7.2 根因

`selectOption` 原先使用 `await user.click(combobox)` 打开 antd 6 `Select`。antd/rc-select 在 selector 容器的 `mousedown` 事件上展开下拉，而 `userEvent.click` 生成的指针事件序列在 CI 的 jsdom 环境中偶发未能可靠驱动该 `mousedown` 展开路径；1 秒的 `waitFor` 超时后 `aria-expanded` 仍为 `false`，导致两个用例随机失败。本地/首次 CI 通过属于时序侥幸，并非稳定行为。

### 7.3 修复方式

仅修改 `frontend/src/app/pages/FxRatesPage.test.tsx` 的 `selectOption` 辅助函数：

- 打开下拉：改用 `fireEvent.mouseDown(combobox)`，事件冒泡到 `.ant-select-selector`，稳定触发 antd 的展开逻辑，替代不稳定的 `user.click`。
- 保留 `waitFor` 等待 `aria-expanded` 变为 `true`（默认 1000ms 超时，未放大）。
- 选项选择与关闭等待保持不变：`findAllByTitle` 定位选项、`user.click` 选中，`waitFor` 等待 `aria-expanded` 变回 `false`。
- 未使用固定 `sleep`，未增加用例超时；两个业务断言（非法指数记法被拦截、`rate` 为字符串且请求不含 `attachmentId`）**完全未改动**。

### 7.4 稳定性复跑（实际执行）

环境等价命令：本机 `pnpm` corepack shim 指向缺失的 `…/pnpm/12.29.0/bin/pnpm.cjs`（`MODULE_NOT_FOUND`），且工作区 `cd` 会触发本机 zsh 的 `GVM_ROOT` 钩子错误。本次以 Node 直接执行已缓存的同一版本 `…/corepack/v1/pnpm/10.28.2/bin/pnpm.cjs`，并用 `--dir <worktree>/frontend` 代替 `cd`，执行 `package.json` 中**同一脚本**；单文件复跑直接调用 `node_modules/vitest/vitest.mjs run`。未修改脚本、依赖或 lockfile。

| 项目 | 命令（等价） | 结果 |
| --- | --- | --- |
| 单文件第 1 次 | `vitest run src/app/pages/FxRatesPage.test.tsx` | 4/4 通过，18.33s |
| 连续复跑 1 | 同上 | 4/4 通过，17.58s |
| 连续复跑 2 | 同上 | 4/4 通过，17.66s |
| 连续复跑 3 | 同上 | 4/4 通过，17.45s |
| 连续复跑 4 | 同上 | 4/4 通过，17.86s |
| 连续复跑 5 | 同上 | 4/4 通过，17.78s |

**单文件连续 5 次全部通过（每次 4/4）**，未再出现 `aria-expanded` 失败。

### 7.5 全量前端门禁（实际执行）

| 脚本 | 结果 |
| --- | --- |
| `pnpm lint`（`eslint .`） | 通过，退出码 0，无错误输出 |
| `pnpm typecheck`（`tsc -b`） | 通过，退出码 0 |
| `pnpm test`（`vitest run`） | **26 个测试文件、156 个测试全部通过**，耗时 22.53s |
| `pnpm build`（`tsc -b && vite build`） | 通过；`dist/assets/index-V1h0tA31.js` 1481.56 kB（gzip 472.94 kB），仅保留 Vite 单 chunk >500 kB 提示 |

### 7.6 警告与噪声（不影响结论）

- 前端测试仍有 jsdom 在 antd 弹层测量滚动条时的 `Not implemented: window.getComputedStyle(elt, pseudoElt)` stderr 噪声，用例全部通过，属既有测试环境噪声。
- 前端构建仍有单 chunk >500 kB 的体积提示，不阻塞门禁。

### 7.7 变更范围

- 修改文件：`frontend/src/app/pages/FxRatesPage.test.tsx`（`selectOption` 打开下拉方式）。
- 生产代码、`FxRatesPage.tsx`、API client、权限、迁移、需求、设计、实现报告、代码审查、任务契约、Spec、workflow、bridge 与交付元数据**均无改动**。
- 上述测试修复已随 `a91e483` 发布：`git show --stat a91e483` 为 4 文件、+102/-17（`FxRatesPage.test.tsx`、`test-report.md`、`release.md`、`manifest.toml`）；其中 `manifest.toml` 为编排元数据（非本次 QA 写入），唯一测试代码改动为上述文件。

## 8. Revision 10：提交状态校正

- 本节仅校正 revision 9 报告中关于测试修复提交状态的过期表述，并补充提交证据；未重新运行任何测试、未修改任何测试或生产代码，测试数字沿用 revision 9：`FxRatesPage.test.tsx` 单文件连续 5 次各 4/4 通过，前端全量 26 个测试文件/156 个测试通过。
- 测试修复已由经理发布为 `a91e48370d2a46f2676aeea86708b2099e45d09d`（`test(base): stabilize FX rate select interaction`）。`git show --stat a91e483` 显示仅修改 `frontend/src/app/pages/FxRatesPage.test.tsx`、`docs/delivery/SPEC-03-01/test-report.md`、`docs/delivery/SPEC-03-01/release.md` 与 `docs/delivery/SPEC-03-01/manifest.toml`（4 文件、+102/-17）。
- 发布后工作区干净，仅保留 bridge 编排对 `docs/delivery/SPEC-03-01/manifest.toml` 的元数据改动（非 QA 写入）；无生产代码或测试代码的工作区改动。
- 历史事实保留：PR #6 在 push `6b52a6c` 后 `frontend` CI 两次因 `FxRatesPage` 下拉测试 `aria-expanded` 时序失败；根因、修复方式与 5 次稳定复跑见 §7，未删除。
- **当前测试结论仍为通过（PASS）**；revision 9 的根因、复跑、全量门禁与 `dry-run` 声明均继续有效。
- `release` 审批在测试修复后已按制度失效，**待用户重新 `批准上线`** 后由经理重新执行发布检查。

## 9. Revision 11：前端汇率用例确定性交互改造与复测

### 9.1 CI 失败现象与事实

- 触发提交：PR #6 在 `ad2641f` 上 `frontend` CI 仍失败，CI run 编号 `49041891411`。
- 失败文件：`frontend/src/app/pages/FxRatesPage.test.tsx`。
- 失败用例：
  - `非法汇率（指数记法）被客户端拦截，不发送请求`
  - `登记请求的 rate 为字符串且不包含 attachmentId`
- 失败断言：两条用例均触发 `Test timed out in 20000ms`，即 **20 秒超时**。
- 上一轮（revision 9）已修复 `aria-expanded` 未展开问题；本轮失败原因是测试交互仍大量使用 `userEvent` 的 `type/click` 慢路径，在 CI 的 jsdom 环境中执行过慢，导致 20 秒用例超时。经理本地连续 5 次复跑虽 4/4 通过，但单次约 17～18 秒，CI 更慢，必须降低测试交互成本而非放大超时。

### 9.2 根因

`userEvent.setup()` 的 `type`/`click` 会逐字符模拟键盘与完整指针事件序列（含延迟、多次 hover/pointer/mouse 事件），在 jsdom 下开销显著。两条超时用例需完成两次 antd Select 选择、一次日期输入、一次文本框输入与多次按钮点击，累计耗时在慢速 CI 上超过 20 秒。这是测试交互成本问题，不是产品断言失效。

### 9.3 确定性交互改造

仅修改 `frontend/src/app/pages/FxRatesPage.test.tsx`，将所有表单交互改为确定性 `fireEvent`：

- 打开 antd `Select`：保留 `fireEvent.mouseDown(combobox)`，替代 `userEvent` 指针序列，稳定触发 antd 展开逻辑。
- 选择选项：`fireEvent.click(option)`。
- 文本/多行输入：`fireEvent.change(input, { target: { value } })`，替代逐字符 `type`。
- 日期：`fireEvent.mouseDown` 打开 + `fireEvent.change` 写入 + `fireEvent.keyDown(Enter)` + `fireEvent.blur` 提交，替代 `user.click` + 键盘模拟。
- 按钮（登记汇率、弹窗“登记”）：`fireEvent.click`。
- 已删除 `@testing-library/user-event` 导入及全部 `user.type`/`user.click` 调用。
- 未使用固定 `sleep`，未放大 `20_000ms` 超时，未跳过用例；两条用例的业务断言（指数记法被客户端拦截且不发送请求；登记请求 `rate` 为字符串且不含 `attachmentId`、`rateDate` 正确）**完全保留、未改动**。

### 9.4 单文件连续 5 次复跑（实际执行）

等价命令（本机 `pnpm` corepack shim 指向缺失的 `…/pnpm/12.29.0/bin/pnpm.cjs`，且 shell 的 `cd` 触发 GVM 钩子错误，故从仓库根目录用 `--root` 直接执行同一 `vitest`）：`node frontend/node_modules/vitest/vitest.mjs run --root frontend src/app/pages/FxRatesPage.test.tsx --reporter=dot`。

| 次数 | 结果 | 耗时（Duration） |
| --- | --- | --- |
| 第 1 次 | 4/4 通过 | 11.15s |
| 第 2 次 | 4/4 通过 | 10.80s |
| 第 3 次 | 4/4 通过 | 10.71s |
| 第 4 次 | 4/4 通过 | 11.15s |
| 第 5 次 | 4/4 通过 | 11.15s |

**单文件连续 5 次全部通过（每次 4/4）**，单次耗时由改造前约 17～18 秒降至约 10.7～11.2 秒，消除了 CI 20 秒超时风险。

### 9.5 全量前端门禁（实际执行）

`pnpm` shim 不可用，使用等价本地入口从仓库根目录执行 `package.json` 中的同一脚本；未修改脚本、依赖或 lockfile：

| 脚本（等价命令） | 结果 |
| --- | --- |
| `pnpm lint`（`eslint .` → `eslint --config frontend/eslint.config.js frontend`） | 通过，退出码 0，无错误输出 |
| `pnpm typecheck`（`tsc -b` → `tsc -b frontend`） | 通过，退出码 0 |
| `pnpm test`（`vitest run` → `vitest run --root frontend`） | 通过：**26 个测试文件、156 个测试全部通过**，耗时 18.64s |
| `pnpm build`（`tsc -b && vite build` → `tsc -b frontend && vite build frontend`） | 通过；`frontend/dist/assets/index-V1h0tA31.js` 1481.56 kB（gzip 472.94 kB），1626 模块，仅保留 Vite 单 chunk >500 kB 提示 |

### 9.6 警告与噪声（不影响结论）

- 两条用例仍会打印 jsdom 的 `Not implemented: window.getComputedStyle(elt, pseudoElt)` stderr 噪声（antd 弹层/表格测量滚动条），用例全部通过，属既有测试环境噪声。
- 前端构建仍有单 chunk >500 kB 的体积提示，不阻塞门禁。

### 9.7 变更范围与结论

- 修改文件：`frontend/src/app/pages/FxRatesPage.test.tsx`、`docs/delivery/SPEC-03-01/test-report.md`、`docs/delivery/SPEC-03-01/release.md`。
- 生产代码、`FxRatesPage.tsx`、API client、权限、迁移、依赖、lockfile、workflow、bridge、任务契约、Spec、需求、设计、实现报告与代码审查**均无改动**。
- 历史事实保留：修订 9 的 `aria-expanded` 根因、修订 10 的提交状态校正记录均未删除。
- **测试结论仍为通过（PASS）**；`release_mode` 仍为 `dry-run`。
- `release` 审批此前已失效，**待用户重新明确 `批准上线`** 后由经理重新执行发布检查；QA 不决定上线。

## 10. Revision 12：DatePicker 弹层与 antd 动效开销消除

### 10.1 第二次 CI 失败事实（保留）

- 触发提交：revision 11 的 `fireEvent` 改造发布为 `5af4313`（`test(base): make FX rate form interactions deterministic`）。
- CI run 编号：`49042951498`（`frontend` job 仍失败）。
- 失败文件：`frontend/src/app/pages/FxRatesPage.test.tsx`，本次文件总耗时 42.73 秒。
- 用例耗时：
  - 前两条只读用例（`列表以字符串原样展示…`、`缺少 fx_rate:register…`）各约 2 秒，通过。
  - `非法汇率（指数记法）被客户端拦截，不发送请求`：18.71 秒，勉强通过。
  - `登记请求的 rate 为字符串且不包含 attachmentId`：20.09 秒，`Test timed out in 20000ms` 超时失败。
- 结论：revision 11 的 `fireEvent` 只解决了输入事件成本；两个表单用例仍接近或超过 20 秒，失败不再是下拉未展开，而是 DatePicker 弹层与 antd 动效在慢速 CI 上被放大。继续放大超时不是首选。

### 10.2 Revision 12 针对性优化（仅测试包装与交互）

仅修改 `frontend/src/app/pages/FxRatesPage.test.tsx`，未修改 `FxRatesPage.tsx`、全局主题或任何生产代码：

- **禁用测试内 antd 动效**：`renderPage` 用 `ConfigProvider theme={{ token: { motion: false } }} wave={{ disabled: true }}` 包裹 `FxRatesPage`，关闭 motion token 与按钮 wave，只作用于本测试，不改全局主题。
- **移除 DatePicker 日历弹层**：`fillRateDate` 删除 `fireEvent.mouseDown(dateInput)`，不再渲染整月日历；日期仅通过 `fireEvent.change` 写入，再用 `fireEvent.keyDown(Enter)` 与 `fireEvent.blur` 提交，登记请求 `rateDate` 仍为 `2026-12-10`。
- **精确 DOM 查询**：下拉改用 `document.querySelector('input[aria-label="…"]')` 精确定位，选项用 `.ant-select-item-option[title="…"]` 限定范围，避免 `getByRole` 可访问名称计算与全文档 `title` 遍历的高开销。
- **选中态等待替代关闭动画等待**：选择币种后不再固定等待 `aria-expanded` 变为 `false`，改为等待选中项 `.ant-select-content` 文本已更新为所选标题，既证明选择生效，又不为空等 antd 关闭动画付出固定成本。
- 仍统一使用 `fireEvent`，不保留 `userEvent` 导入及 `user.type`/`user.click`；未使用固定 `sleep`，未放大 `20_000ms` 超时，未跳过用例。
- 业务断言完全保留：指数记法被客户端拦截且不发送登记请求；登记请求 `rate` 为字符串、`rateDate` 正确、不含 `attachmentId`。

### 10.3 单用例耗时对比（优化前 → 优化后）

| 用例 | revision 10（CI run 49041891411） | revision 11（CI run 49042951498） | revision 12（本机验收） |
| --- | --- | --- | --- |
| `非法汇率（指数记法）被客户端拦截，不发送请求` | 超时（20s） | 18.71s | 约 2.6～2.8s |
| `登记请求的 rate 为字符串且不包含 attachmentId` | 超时（20s） | 20.09s 超时 | 约 2.6～2.8s |

### 10.4 QA 已完成的 5 次单文件复跑（revision 12）

`node frontend/node_modules/vitest/vitest.mjs run --root frontend src/app/pages/FxRatesPage.test.tsx --reporter=dot`：

| 次数 | 结果 | 文件总耗时 | 两个表单用例耗时 |
| --- | --- | --- | --- |
| 第 1 次 | 4/4 通过 | 7.98s | 2.60～2.76s |
| 第 2 次 | 4/4 通过 | 7.07s | 2.60～2.76s |
| 第 3 次 | 4/4 通过 | 7.16s | 2.60～2.76s |
| 第 4 次 | 4/4 通过 | 7.07s | 2.60～2.76s |
| 第 5 次 | 4/4 通过 | 7.24s | 2.60～2.76s |

**单文件连续 5 次全部通过（每次 4/4）**，文件总耗时由约 17～18 秒降至约 7～8 秒，两个表单用例稳定在约 2.6～2.8 秒，配合完整套件仍为 CI 留出 20 秒余量。**测试结论仍为通过（PASS）**，`release_mode` 仍为 `dry-run`。

## 11. Revision 13：证据补齐与门禁复跑

- 本轮为 revision 12 的收尾：仅补齐测试/发布证据并复跑门禁，`FxRatesPage.test.tsx` 测试代码未再改动（工作区该文件已是 revision 12 定稿）。
- 审查 `git diff`：工作区改动仅 `frontend/src/app/pages/FxRatesPage.test.tsx`（测试交互优化）与 bridge 编排维护的 `docs/delivery/SPEC-03-01/manifest.toml`（非 QA 写入），无生产代码、需求、设计或依赖改动。
- 静态核验：`rg 'userEvent|user\.type|user\.click'` 在测试文件为 0 命中；`fireEvent.change/click/mouseDown` 命中 11 处；`mouseDown(dateInput)` / `mouseDown(...汇率日期...)` 为 0 命中（日历弹层已移除）。
- 本次门禁复跑（本机实测，等价命令见 §1.3）：单文件 4/4 通过、7.61s；全量 `vitest run` 26 个测试文件/156 个测试全部通过、20.64s；`lint`（`eslint .`）、`typecheck`（`tsc -b`）、`build`（`tsc -b && vite build`）均退出码 0，构建产物 `dist/assets/index-V1h0tA31.js` 1481.56 kB（gzip 472.94 kB），仅保留 Vite 单 chunk >500 kB 提示。
- 历史事实保留：revision 9 的 `aria-expanded` 根因、revision 10 的提交状态校正、revision 11 的 `fireEvent` 改造、revision 12 的第二次 CI（`49042951498`）与动效优化记录均未删除。
- **测试结论仍为通过（PASS）**；`release_mode` 仍为 `dry-run`。`release` 审批此前已失效，**待用户重新明确 `批准上线`** 后由经理重新执行 `run-release-check` 与 CI；QA 不决定上线。
