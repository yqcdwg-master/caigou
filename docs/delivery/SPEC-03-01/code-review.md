# SPEC-03-01 代码审查（revision 7）

| 项目 | 内容 |
| --- | --- |
| 任务号 | SPEC-03-01 |
| Revision | 7 |
| Spec | SPEC-03-base-data-and-suppliers |
| 角色 | TL |
| 审查范围 | `main...71b7fa5` |
| 复审对象 | `71b7fa5 fix(base): serialize base data version checks` |
| 日期 | 2026-12-12 |

## 1. 审查结论

**结论：PASS**

针对 `main...71b7fa5` 当前实现，未发现未解决的 `BLOCKER` 或 `MAJOR`。首次审查遗漏的基础数据编辑/启停乐观锁丢失更新是真实缺陷，Dev 在 `71b7fa5` 中通过“对象级范围检查 → 行锁 → 锁定后校验版本 → 持锁写入 → 提交”修复，编辑与启停两条路径均已覆盖；新增真实 PostgreSQL 并发用例可以区分旧实现（旧实现两个请求都成功、版本只到 2）与修复后实现（恰好一个成功、一个 409 语义冲突）。8 项已知偏差仍判定为可接受，本轮仅余 `MINOR`/`NIT` 级建议，不构成合并阻塞。建议进入 QA。

## 2. 审查范围与证据

**审查基线**

- 审查范围：`main...71b7fa5`，共 73 个文件（`git diff --stat main...71b7fa5`）。
- 修复提交 `71b7fa5` 仅改动 5 个文件：`backend/src/caigou/platform/base/repository.py`（+17）、`backend/src/caigou/platform/base/service.py`（+15/-5）、`backend/tests/integration/test_base_concurrency.py`（新增 288 行）、`implementation.md`（+131，文档）、`manifest.toml`（6 行，bridge 元数据）。不涉及 API 路由、响应模型、迁移或前端。
- 本工作区存在未提交的 `docs/delivery/SPEC-03-01/manifest.toml`（`IN_DEVELOPMENT`→`IN_REVIEW` 及 job id/时间戳），属任务编排元数据，非本次审查写入；本审查未改动任何文件，仅写本报告。

**实际执行的命令（本审查独立运行）**

| 命令 | 结果 |
| --- | --- |
| `git status --short`、`git log --oneline main..71b7fa5`、`git show --stat 71b7fa5`、`git diff --stat main...71b7fa5` | 确认范围与修复提交内容 |
| `git show 71b7fa5 -- backend/src/caigou/platform/base/{repository,service}.py` | 逐行核对修复 diff |
| `uv run --directory /Users/apple/code/caigou/backend --no-sync ruff check <worktree>/backend/src <worktree>/backend/tests` | `All checks passed!` |
| `uv run --directory /Users/apple/code/caigou/backend --no-sync mypy --config-file <worktree>/backend/pyproject.toml <worktree>/backend/src` | `Success: no issues found in 46 source files` |
| `uv run ... --env-file /tmp/caigou_spec03_test.env pytest -q <worktree>/backend/tests/integration/test_base_concurrency.py` | `3 passed`（`.`×3） |
| `uv run ... --env-file /tmp/caigou_spec03_test.env pytest -q <worktree>/backend/tests/api/test_base_data.py` | `7 passed`（仅有既有 Starlette/httpx 弃用警告） |

测试使用 `CAIGOU_TEST_DATABASE_URL` 指向的独立测试库；`backend/tests/conftest.py:44-49` 强制库名以 `_test` 结尾，`migrated_database` fixture 在每个用例前重置并 `alembic upgrade head`（`conftest.py:154-159`），未连接生产库。

**明确未执行（不作为通过证据）**

- 后端全量 `pytest` 未在本审查复跑；仅抽跑并发与基础数据 API 两个文件。
- 前端 `pnpm lint/typecheck/test/build` 未在本审查复跑（本轮修复不涉及前端）。
- 因此 `implementation.md` 中的 `216 passed`、前端 156 用例等数字仅作被审记录，本审查不将其作为独立结论。

**主要阅读文件**

- 治理/需求/设计：`AGENTS.md`、`MANAGER_PLAYBOOK.md` §5.5/§9/§10、`spec.md`、`requirements.md`、`design.md` §2～§7、`implementation.md`（含第 8 节）。
- 后端：`platform/base/{repository,service}.py`、`db/session.py`、`api/{base_data,base_common}.py`、`repository.py` 中供应商/联系人锁定路径。
- 测试：`tests/integration/test_base_concurrency.py`、`tests/api/test_base_data.py`、`tests/api/test_suppliers.py`、`tests/integration/test_supplier_import.py`、`tests/integration/test_base_constraints.py`、`tests/unit/test_base_values.py`、`tests/conftest.py`。
- 前端：`shared/api/baseData.ts`、`app/auth/RequireAction.tsx`、相关页面测试（仅核对权限/错误/精度契约，未执行）。

## 3. 需求与设计一致性

- 修复与 `design.md` §5.2“编辑/状态动作：权限检查 → 读取资源（组织范围检查）→ 校验 If-Match → 更新 → version+1 → 写审计 → commit”的意图一致，并补强了“版本校验与写入必须原子”这一并发语义。
- 基础数据的接口路径、字段、`ETag`/`If-Match` 规则、409 `VERSION_CONFLICT` 的 `details.currentVersion`/`current`、状态动作“已是目标状态仍 version+1”均未改变，与设计 §3.4 一致。
- 供应商导入、汇率、权限矩阵、组织范围、审计与迁移行为在本轮修复中未被触碰，仍与需求/设计一致。
- 供应商 `version`“联系人变化也递增”的语义成立：联系人唯一写入路径是导入，导入对已存在供应商经 `_apply_supplier_update` 递增版本（`service.py:445`）。未记为缺陷。

8 项已知偏差逐项判定：

| # | 偏差 | 判定 | 依据 |
|---|------|------|------|
| 1 | 前端用响应体 `version` 组装 `If-Match`，不解析响应 `ETag` 头 | 可接受 | 服务端 `etag(version)` 与资源 `version` 同源（`api/base_common.py:70-71`、`api/base_data.py:307`）；前端 `baseData.ts:104-106` 生成的 `"<version>"` 与后端解析一致（`base_common.py:74-85`）。存在隐式耦合，见 §8。 |
| 2 | 导入复用认证依赖已开启的请求级事务并提交 | 可接受 | `import_suppliers` 先判断 `session.in_transaction()`，已在事务则复用并在末尾提交，否则 `begin()`（`service.py:285-291, 388-389`）；异常由 `get_session` 回滚（`db/session.py:13-19`），原子性成立，并有 `test_supplier_import.py:303` 覆盖。 |
| 3 | 状态动作 409 仅失效列表并提示，不打开详情重填 | 可接受 | 不静默覆盖，安全优先；仅 UX 与设计描述不同。 |
| 4 | 供应商详情抽屉额外展示编码/外部 ID/统一编码/版本/同步时间 | 可接受 | 只读展示，未扩大查询范围或权限。 |
| 5 | 菜单动作过滤仅用于 SPEC-03 新增项，既有 IAM 菜单保持原行为 | 可接受 | IAM 菜单为既有已验收页面，避免改变 SPEC-02 导航语义。 |
| 6 | 文件选择使用原生 `<input type="file">` 而非 antd `Upload` | 可接受 | 功能与安全等价（`.json`、≤10 MB），仅组件一致性差异。 |
| 7 | 汇率登记请求体不发送 `attachmentId` | 可接受 | 省略等价于 `null`；服务端对非空 `attachmentId` 返回 `ATTACHMENT_NOT_SUPPORTED`（`test_fx_rates.py:165`），未引入附件范围。 |
| 8 | 基础数据列表/详情 `response_model_exclude_none=True` | 可接受 | 可空字段以缺省表达，前端按可选处理；与供应商响应显式 `null` 风格不同，见 §8。 |

## 4. 后端正确性、安全与迁移

### 4.1 首次审查遗漏的并发缺陷复审

**根因（修复前）**：旧 `update_base_data`/`change_base_data_status` 只做普通 `SELECT` 读取实体，随后在 Python 比较 `entity.version`、递增并提交。在 PostgreSQL `READ COMMITTED` 下普通 `SELECT` 不加锁也不阻塞，两个并发事务都能读到版本 1 并通过校验，最终两个 `UPDATE` 先后提交、后提交者覆盖先提交者，版本只到 2，两个请求都返回成功，`VERSION_CONFLICT` 契约失效。首次审查只看到“有版本比较”和单请求 409 用例，未覆盖并发写入交错，属于审查遗漏。

**修复机制（`71b7fa5`）**：

1. 先 `get_base_entity` 做存在性判断，再对有组织归属的类型用 `_authorized_org_ids` 做对象级范围检查，越权在持锁前返回 `ResourceNotFoundError(out_of_scope=True)`（`service.py:626-632, 692-698`）。
2. 新增 `BaseRepository.lock_base_entity`：`SELECT ... FOR UPDATE` 且 `.execution_options(populate_existing=True)`（`repository.py:382-397`）。`READ COMMITTED` 下若该行被并发事务锁定，本次锁定读取会等待其提交/回滚，随后按最新已提交行返回；`populate_existing` 强制刷新 ORM 身份映射，避免读到旧属性。
3. 版本比较改用**锁定读取后**的 `entity.version`；不一致时在持锁事务内读取当前快照并抛 `VersionConflictError`（`service.py:636-641, 701-706`）；一致时在同一持锁事务内更新字段/状态、`version += 1`、写审计、`commit`（`service.py:643-681, 708-725`）。

**逐项结论**：

- 行锁确实覆盖“读取版本 → 校验 → 写入 → 提交”的完整竞态窗口：版本只在 `FOR UPDATE` 之后读取，写入与提交仍持锁，第二个提交者必然看到已递增的版本。
- `populate_existing=True` 保证身份映射被最新已提交值刷新；成功/冲突两分支读取的都是加锁后的快照。
- 编辑与启停两条路径都已修复，未发现遗漏的第三条 base 数据版本写入路径；供应商导入的版本递增走 `FOR UPDATE`（`service.py:428, 445`），汇率无更新。
- 冲突方在写审计前抛出，`_audit` 未执行；`get_session` 在异常时 `rollback` 释放锁（`db/session.py:17-19`），API 将 `VersionConflictError.current.version` 映射为 409 的 `details.currentVersion`（`api/base_common.py:282-294`、`api/base_data.py:303-304, 342-343`）。
- 组织范围检查仍在持锁前执行，越权保持 404 且不写业务审计。
- 单行锁、确定性单资源加锁，无跨行/跨表加锁顺序，不引入本路径死锁；锁持有范围仅为一次更新加审计与提交，冲突路径读取一次后即回滚，持锁时间短。
- 修复未改变任何 API、响应、前端或迁移契约（见 §2 的提交文件清单）。

**新测试能否捕获旧实现**：能。`test_base_concurrency.py` 用第三方 `asyncpg` 连接先 `BEGIN` 并对目标行 `SELECT ... FOR UPDATE`（`150-165`），再并发启动两个独立会话的写请求，并通过轮询 `pg_locks` 中未授予锁数量确认两者已阻塞（`84-108, 166-171`），不使用固定 `sleep`。旧实现的两个请求会在 `UPDATE` 阶段阻塞后都成功（版本 1→2，双成功）；新实现则在 `FOR UPDATE` 读取阶段串行化，后到者读到版本 2 返回冲突。因此 `len(successes)==1 && len(conflicts)==1` 的断言可区分两种实现。`test_concurrent_edit_allows_single_winner`（`186-218`）与 `test_concurrent_status_action_increments_version_once`（`221-256`）分别校验最终 `version==2`、内容/状态等于成功方、对应业务审计恰好 1 条；`test_out_of_scope_update_still_returns_not_found`（`259-288`）校验越权 404 且版本/内容/审计不变。本审查实跑该文件为 `3 passed`。

### 4.2 其他后端正确性与安全

- **迁移**：`20261212_0003_base.py` 为新增 revision，`down_revision=20261212_0002`，本轮修复未触碰迁移；`0001/0002` 未被修改。`test_base_migration.py:72`、`test_migrations.py:146` 覆盖升级/降级/再升级。
- **权限与数据范围**：6 个权限码与角色矩阵由 `register_permission`/`register_role_permissions` 幂等注册；基础数据 SQL 级组织谓词、跨组织详情 404 + `OUT_OF_SCOPE` 审计、客户端 `orgId` 越权 403 均由 API 测试覆盖（`test_base_data.py:173, 228, 267`）。
- **乐观锁契约**：缺 `If-Match` → 428，版本不匹配 → 409 且回传 `currentVersion`/摘要；`test_base_data.py:97-133` 覆盖。
- **汇率精度**：全链路 `Decimal` + `numeric(20,10)`，正则只接受十进制字符串，`format_rate` 固定 10 位（`test_base_values.py:59-83`）。
- **审计与敏感信息**：业务审计与写入同事务；拒绝访问走独立短事务；导入审计仅记录计数/时间/外部 ID 摘要，不记录联系人邮箱/电话。修复未改变审计动作或字段。
- **发现**：见 §7，仅 MINOR/NIT。

## 5. 前端正确性、权限与错误处理

- 本轮修复 `71b7fa5` 未改动前端代码；复核既有前端实现仍满足设计 §6：7 条 SPEC-03 路由由 `RequireAction` 守卫，缺少动作渲染禁用页且不挂载子页面；写按钮由 `allowedActions` 控制；查询构造器不发送 `orgId/deptId`；统一 `ProblemAlert` 展示 `title/status/code/detail/traceId`。
- 基础数据编辑/启停发送 `If-Match: "<version>"`（`shared/api/baseData.ts:104-137`），409 不静默覆盖；汇率以字符串原样展示，不经过 `Number()`；供应商状态以文字表达停用/黑名单风险。
- 偏差 1（用响应体 `version` 代替 `ETag` 头）不改变服务端判定，残留耦合见 §8。
- 本审查未复跑前端门禁，因此不对前端测试/构建结果作独立通过结论；前端在修复提交中无 diff，不存在本轮回退风险。

## 6. 测试覆盖与质量门禁

本审查实跑的针对性门禁：Ruff 通过、严格 mypy（46 文件）通过、`test_base_concurrency.py` 3 passed、`test_base_data.py` 7 passed。全量后端与前端门禁未在本审查复跑（见 §2）。

AC-01～AC-09 覆盖映射（基于实际测试文件，覆盖结论为“有自动化证据”；跨 Spec 部分标注 N/A）：

| AC | 主要覆盖证据 | 结论 |
|----|--------------|------|
| AC-01 首次导入 | `tests/api/test_suppliers.py:73`；`tests/integration/test_supplier_import.py:88`；`SupplierImportPage.test.tsx` | 覆盖 |
| AC-02 重复导入幂等 | `test_suppliers.py:112`；`test_supplier_import.py:122` | 覆盖 |
| AC-03 结构错误整批回滚 | `test_suppliers.py:164`；`test_supplier_import.py:146`；`tests/unit/test_base_import_validation.py:43` | 覆盖 |
| AC-04 停用/黑名单风险可见 | `test_suppliers.py:197`；`shared/domain/supplierStatus.ts`；`SupplierListPage.test.tsx` | 覆盖（“历史业务记录保留”属跨 Spec，N/A） |
| AC-05 编码稳定与停用可识别 | `test_base_data.py:48, 136`；`tests/integration/test_base_constraints.py:120`；`BaseDataPage.test.tsx` | 覆盖（“历史单据显示”属跨 Spec，N/A） |
| AC-06 汇率精度 | `test_fx_rates.py:86, 116, 151`；`tests/unit/test_base_values.py:59-83`；`FxRatesPage.test.tsx` | 覆盖 |
| AC-07 组织隔离/客户端不可扩权 | `test_base_data.py:173, 228, 267`；`test_suppliers.py:241` | 覆盖 |
| AC-08 未授权 403 + 入口隐藏 + 审计 | `test_base_data.py:297`；`test_suppliers.py:241, 268`；`RequireAction.test.tsx`；各页面隐藏按钮用例 | 覆盖 |
| AC-09 并发与重复提交 | `test_supplier_import.py:250`（并发同 `externalId`）、`test_suppliers.py:112/140`（重复/陈旧快照） | 覆盖 |

补充：AC-09 针对供应商导入；基础数据编辑/启停的乐观锁并发属于设计 §5.2 的并发语义，由本轮新增 `test_base_concurrency.py` 单独覆盖（见 §4.1）。

质量门禁说明：本审查未运行全量 `pytest` 与前端四命令，故不独立确认 `216 passed`/前端 156 用例；Ruff、mypy、并发用例与基础数据 API 用例已由本审查实跑通过。QA 需在目标 commit 上复跑全量门禁。

## 7. 发现

**BLOCKER / MAJOR：未发现（针对 `main...71b7fa5` 当前实现）。** 首次审查遗漏的丢失更新在修复前属严重缺陷，已在 `71b7fa5` 修复并经本审查复核，不再是当前代码的问题（详见 §4.1）。

**MINOR-1（测试同步判据未限定到本用例锁）** — `backend/tests/integration/test_base_concurrency.py:94-99`
`_wait_for_blocked_writers` 统计的是全库 `SELECT count(*) FROM pg_locks WHERE NOT granted`，未按 `database`/`relation`/目标 PID 过滤。若测试库上同时存在其他未授予锁，可能提前释放第三方锁，削弱“两个写请求均已阻塞”的同步强度，造成偶发不稳定或对旧实现判据的弱化。当前测试库为独立 `_test` 库且默认串行执行，实跑 `3 passed`，不影响本次结论。建议按目标行 `relation`/数据库过滤或直接观察两个 writer 的 PID。

**NIT-1（辅助函数语义名不符）** — `backend/src/caigou/platform/base/service.py:640-641, 705-706, 728-734`
冲突分支用 `_base_row_after_write` 读取“未写入”的当前快照，函数名暗示写后读取；逻辑正确，但建议改名为 `_current_base_row` 或增加注释，避免后续误用。

**NIT-2（加锁前置条件仅靠文档约束）** — `backend/src/caigou/platform/base/repository.py:382-397`
`lock_base_entity` 要求调用方先完成对象级范围检查，docstring 已说明，但签名/返回类型为 `Any`，无法从类型层阻止“未做范围检查直接加锁”的误用。属可维护性建议，可在后续重构时收紧。

## 8. 残余风险

1. **并发用例仅直接覆盖组织归属类型（categories）**：`uoms`/`currencies` 走同一 `update_base_data`/`change_base_data_status` 代码路径，仅跳过组织检查，逻辑上等价；但未对其单独做并发真实库用例。后续若为全局类型引入独立分支，需补充。
2. **并发 409 端到端覆盖**：并发集成用例在 service 层断言 `VersionConflictError.current.version`，API 层 409/`currentVersion` 由非并发用例覆盖（`test_base_data.py:97-133`）。二者拼接足以证明契约，但没有“真实并发 → HTTP 409”的单一端到端用例。
3. **前端门禁未在本轮复跑**：本轮修复无前端 diff，风险低；QA 仍需在目标 commit 上独立跑 `pnpm lint/typecheck/test/build`，并在真实后端做一次导入、409、403、422 联调（现有前端为 MSW 级）。
4. **`If-Match` 与 `ETag` 隐式等价（偏差 1）**：当前服务端同源；若后续引入弱 `ETag` 或改变版本语义，前后端需同步，建议在契约文档显式声明等价关系。
5. **响应空值风格不一致（偏差 8）**：基础数据 `exclude_none` 与供应商显式 `null` 并存，前端已兼容；契约文档应注明“缺省即 null”。
6. **首次审查的盲区**：缺少并发写用例时，仅凭“有版本比较”无法证明不会丢失更新。建议 QA/后续 Spec 将并发写（编辑、状态、导入）纳入固定回归。
7. **工作区元数据**：`manifest.toml` 存在未提交的状态/时间戳变更（`IN_REVIEW`），合并前需由经理确认其来源与审批绑定；本审查未改动该文件。

**QA 建议**：建议进入 QA。QA 应在 `71b7fa5`（或其后仅元数据提交）上复跑后端全量与前端四门禁，并在真实 PostgreSQL 上重点复核基础数据并发编辑/启停“恰好一个成功、失败方 409 且无业务审计、版本只 +1”，以及导入并发幂等、组织越权 403/404 与汇率精度。
