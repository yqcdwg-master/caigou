# SPEC-03-01 代码审查

## 1. 审查结论

**结论：PASS**

本次审查未发现 BLOCKER 或 MAJOR 级问题。实现与需求、设计的主体契约一致，权限、数据范围、事务/并发与审计防护有代码和测试支撑；已记录的 8 项偏差逐项判定为可接受（详见第 3 节）。仅存在少量 MINOR/NIT 级可维护性与测试覆盖建议，不构成合并阻塞。建议进入 QA 阶段。

## 2. 审查范围与证据

**审查基线**

- 审查范围：`main...e04e724`（含后端 `c733237`、前端 `e04e724`，其前序准备提交 `16a7cb4`）。
- 本地 HEAD 为 `bdc7562 chore(spec-03): prepare TL code review`，该提交只准备审查产物，不含产品代码。
- 工作区存在 `docs/delivery/SPEC-03-01/manifest.toml` 的未暂存修改；经核对非本次审查所写，本审查未改动任何文件（除本文件）。

**实际执行的命令**

- `git status`、`git log --oneline`、`git show --stat`（读取提交范围与基线）。
- `git diff --stat main...e04e724` → 71 files changed, 12578 insertions(+), 45 deletions(-)。
- `git diff --name-status main...e04e724 -- backend/migrations` → 仅 `A backend/migrations/versions/20261212_0003_base.py`，证明 `0001`/`0002` 未被修改。
- 代码与文档通过 Read/Grep 直接读取（见下）。

**实际未执行的命令（明确记为“未运行”，不引用为实现证据）**

- `uv run ruff check`、`uv run pytest ...`：`uv` 在本环境触发 approval 限制（且 shell 初始化的 `uv` 报 `GVM_ROOT not set`），**未运行**。
- 前端 `pnpm lint/typecheck/test/build`：**未运行**。
- 因此实现报告（`implementation.md`）中的测试与构建数字仅作为被审对象记录，不作为本审查的独立证据。

**主要阅读文件**

- 治理与需求：`AGENTS.md`、`docs/development/MANAGER_PLAYBOOK.md`（§5.5/§9/§10）、`docs/specs/SPEC-03-base-data-and-suppliers/spec.md`、`docs/delivery/SPEC-03-01/{requirements,design,implementation}.md`。
- 后端：`platform/base/{values,models,permissions,importing,repository,service,seed}.py`、`api/{suppliers,base_data,fx_rates,base_common,router,auth}.py`、`db/session.py`、`migrations/versions/20261212_0003_base.py`、`cli/{seed_base_data,bootstrap_iam}.py`、`platform/iam/permissions.py`。
- 后端测试：`tests/api/{test_suppliers,test_base_data,test_fx_rates}.py`、`tests/integration/{test_supplier_import,test_base_constraints,test_base_migration,test_base_seed,test_bootstrap_iam,test_migrations}.py`、`tests/unit/{test_base_values,test_base_import_validation,test_base_permissions,test_permissions}.py`。
- 前端：`app/{router,navigation}.tsx`、`app/layout/AppLayout.tsx`、`app/auth/RequireAction.tsx`、`app/pages/{SupplierListPage,SupplierImportPage,BaseDataPage,FxRatesPage}.tsx`、`shared/api/{client,suppliers,baseData,fxRates}.ts`、`shared/domain/supplierStatus.ts` 及对应 `*.test.{ts,tsx}`。

## 3. 需求与设计一致性

主体一致：6 个权限码与角色矩阵、7 张表与约束/索引命名、problem+json 错误码、`ETag`/`If-Match`、供应商导入的“先校验后写入 + 外部 ID upsert + 快照时间跳过”、汇率十进制字符串、组织范围只可收窄，均与 `design.md` 对应。未发现超出设计的功能蔓延；种子与权限注册属于设计既定范围。

对 8 项偏差的逐项判定：

| # | 偏差 | 判定 | 说明 |
|---|------|------|------|
| 1 | 前端用响应 `version` 构造 `If-Match`，不读 `ETag` 响应头 | 可接受 | 服务端 `etag(version)` 与响应体 `version` 同源（`api/base_common.py`），语义等价；`client.ts` 不向调用方暴露响应头是既有约束。残余耦合风险见第 8 节。 |
| 2 | 导入复用认证依赖已开启的请求事务并提交 | 可接受 | `db/session.py` 的 `get_session` 不主动开始事务；导入在“已在事务中”时不重复开启，异常仍由 `get_session` 回滚，原子性成立；并发用例通过。事务归属分散的系统性风险见第 7 节 MINOR-1。 |
| 3 | 基础数据状态动作 409 时仅失效列表并提示，不打开详情表单 | 可接受 | 不静默覆盖，安全优先；仅 UX 与设计描述不同。 |
| 4 | 供应商抽屉额外展示编码/外部 ID/统一编码/版本/同步时间 | 可接受 | 只读展示，未扩大查询范围或权限。 |
| 5 | 菜单动作过滤只作用于 SPEC-03 新增项，IAM 菜单不变 | 可接受 | IAM 菜单为既有页面，且 `navigation.tsx` 对 `/iam/users` 有意不设 `requiredAction`。 |
| 6 | 使用原生 `<input type="file">` 代替 antd `Upload` | 可接受 | 功能与安全等价，仅组件一致性差异。 |
| 7 | 汇率登记请求体省略 `attachmentId` | 可接受 | 省略等价于 `null`；服务端对非空 `attachmentId` 返回 `ATTACHMENT_NOT_SUPPORTED`，未引入附件范围。 |
| 8 | 基础数据列表/详情 `response_model_exclude_none=True` | 可接受 | 可空字段以“缺省”而非 `null` 返回，前端已按可选处理；与供应商响应的显式 `null` 风格不一致，见第 7 节 NIT-4。 |

关于供应商 `version`“联系人变化也递增”（`design.md:104`）：导入对已存在供应商总会经 `_apply_supplier_update` 递增 `version`（`service.py:445`），而联系人的唯一写入路径正是导入，因此该设计语义实际成立，未记为缺陷。

## 4. 后端正确性、安全与迁移

- **迁移**：`20261212_0003_base.py` 为新增文件，`down_revision=20261212_0002`，按依赖顺序建 7 表及命名约束/索引，`downgrade` 逆序删除并 `DROP SCHEMA IF EXISTS base`；`0001/0002` 未被改动（见第 2 节命令）。`test_base_migration.py:72` 验证 0003→0002→head 往返及表集合清空。未见破坏性变更。
- **导入原子性**：结构校验在任何写入前完成（422、零写入），随后按 `externalId` 确定性排序、`FOR UPDATE` + `INSERT ... ON CONFLICT DO NOTHING`、快照过期跳过、联系人 `(supplier_id, match_key)` + 部分唯一索引同步；并发同 `externalId` 与重复提交有集成用例覆盖。
- **权限与数据范围**：6 个权限码与角色基线由 `register_permission`/`register_role_permissions` 注册且幂等；供应商客户端传 `orgId/deptId` → 403 `DATA_SCOPE_DENIED` 并审计；基础数据 SQL 级组织谓词，跨组织详情 404 + `OUT_OF_SCOPE` 审计，`ALL_AUDIT` 只读。
- **乐观锁**：缺少 `If-Match` → 428；版本不匹配 → 409 `VERSION_CONFLICT` 且回传当前版本/快照；状态动作幂等仍 `version+1`。
- **汇率精度**：全链路 `Decimal` + `numeric(20,10)`，正则只接受 10 位内十进制字符串，输出 `format_rate` 固定 10 位；未使用浮点。
- **审计与敏感信息**：业务审计与写入同事务；拒绝访问走独立短事务并吞掉审计失败不影响原响应；导入审计只记录计数、`syncedAt` 与外部 ID 摘要，未记录联系人邮箱/电话。
- **发现**：事务归属与 `IntegrityError` 归类见第 7 节 MINOR-1/NIT-1；无 BLOCKER/MAJOR。

## 5. 前端正确性、权限与错误处理

- **路由与菜单**：7 条 SPEC-03 路由均包裹 `RequireAction`，缺少动作时渲染禁用页且不挂载子页面；菜单按 `allowedActions` 过滤，无角色名推断。
- **按钮级权限**：导入、新增、编辑、停用、登记等写入口均以 `ActionButton`/`isActionAllowed` 控制，页面测试验证“仅有读权限时隐藏”。
- **错误展示**：统一 `ProblemAlert` 展示 `title/status/code/detail/traceId/fieldErrors`；导入 422 展示逐行 `index/externalId/field/message` 并提示整批未写入；`DUPLICATE_RATE_REFERENCE` 展示 `existingId`；409 不静默覆盖。
- **数据范围**：`suppliers/baseData/fxRates` 查询构造器只拼接白名单参数，不发送 `orgId/deptId`；基础数据组织选项来自 `/me` 授权组织。
- **精度与风险文案**：汇率以字符串原样展示，不经过 `Number()`；供应商状态用文字表达“停用（不得用于新邀请）/黑名单（不得邀请和授标）”，未知状态原样展示。
- **发现**：均为已记录偏差，无 MAJOR；测试为 MSW 级，见第 8 节。

## 6. 测试覆盖与质量门禁

新增测试中未发现无条件 `skip`/`xfail` 或空断言；条件性数据库跳过沿用既有 fixture 约定。AC 映射如下（映射基于实际测试文件，不复述实现报告）：

| AC | 主要覆盖证据 | 判定 |
|----|--------------|------|
| AC-01 首次导入 | `tests/api/test_suppliers.py:73`、`tests/integration/test_supplier_import.py:88`；前端 `SupplierImportPage.test.tsx:68` | 覆盖 |
| AC-02 重复导入幂等 | `test_suppliers.py:112`、`test_supplier_import.py:122`；前端导入成功用例 | 覆盖 |
| AC-03 结构性错误整批回滚 | `test_suppliers.py:164`、`test_supplier_import.py:146`、`unit/test_base_import_validation.py:43`；前端 422 用例 | 覆盖 |
| AC-04 停用/黑名单可见 | `shared/domain/supplierStatus.ts`、`SupplierListPage.test.tsx:57`、`test_suppliers.py:197` | 覆盖（“历史快照”属跨 Spec，N/A） |
| AC-05 编码唯一与停用可识别 | `test_base_data.py:48,136,267`、`integration/test_base_constraints.py:120`、`BaseDataPage.test.tsx:64` | 覆盖（“历史单据显示”属跨 Spec，N/A） |
| AC-06 汇率精度 | `test_fx_rates.py:86,116,151,165`、`unit/test_base_values.py`、`FxRatesPage.test.tsx` | 基本覆盖；缺字段负例见 MINOR-2 |
| AC-07 组织隔离/不可扩权 | `test_base_data.py:173,228`、`test_suppliers.py:241`、`shared/api/*.test.ts` | 覆盖 |
| AC-08 403 + 入口隐藏 + 审计 | `test_base_data.py:297`、`test_suppliers.py:241,268`、`RequireAction.test.tsx`、各页面隐藏按钮用例 | 基本覆盖；导入 403 审计断言见 MINOR-2 |
| AC-09 并发/重复提交 | `test_supplier_import.py:250`、`test_suppliers.py:112`、`test_supplier_import.py:122` | 覆盖 |

质量门禁说明：本审查**未运行** lint/typecheck/test/build（见第 2 节），因此不独立确认实现报告中的 `213 passed`、Ruff/mypy、前端 `156 tests` 等数字；这些需由 QA 在目标 commit 上复跑确认。

## 7. 发现

**BLOCKER / MAJOR：未发现。**

**MINOR-1（可维护性/事务归属）** — `backend/src/caigou/platform/base/service.py:388-389, 601-603, 615, 675, 714`
Service 层直接对请求级 session 执行 `commit()`/`rollback()`，导入路径又按“认证是否已开启事务”条件提交。当前单请求场景正确（集成用例证明复用事务与回滚），但单元工作边界不清晰：调用方无法安全组合多个 service 调用为单一原子操作。附带：`create_base_data` 的 `except IntegrityError` 会把任何完整性错误（含审计写入等非编码约束）统一映射为 409 `DUPLICATE_CODE`（`service.py:601-603`）。建议后续将提交/回滚上移到 API/unit-of-work 层，并仅在唯一键冲突时返回重复码。

**MINOR-2（测试覆盖缺口）** — `backend/tests/api/test_fx_rates.py:137-149`、`backend/tests/api/test_suppliers.py:268-277`
AC-06 的负例覆盖了空 `source`、非法 `rateDate` 格式、非正数、指数记法、超精度，但未显式覆盖“缺少 `rateDate`”和“缺少 `source`”；AC-08 的导入 403 用例只断言状态码，未断言安全审计被写入（列表 403 的审计已被 `test_suppliers.py:253-256` 覆盖，同一 `action_guard` 路径）。属覆盖完备性建议，不影响主体正确性。

**NIT-1（请求体就地修改）** — `backend/src/caigou/platform/base/service.py:927-928`
`_validate_base_data_fields` 用 `body.pop("code"/"orgId")` 修改调用方传入的字典。FastAPI 每请求独立解析，当前无副作用，但隐式修改入参不利于复用与测试，建议改为局部副本或忽略字段。

**NIT-2（未使用常量）** — `backend/src/caigou/platform/base/importing.py:28`
`MAX_SOURCE_ROWS = 10_000` 无引用；实际行数上限由 `MAX_SUPPLIERS=1000` 约束。属死代码，建议删除或落实为校验。

**NIT-3（类级可变默认值）** — `backend/src/caigou/platform/base/importing.py:100-104`
`ImportValidationError._raw` 为类属性可变默认值；`with_raw` 通过实例赋值遮蔽，当前无跨请求污染，但若改为就地修改将产生并发共享风险。建议改为实例级初始化或构造参数。

**NIT-4（响应风格不一致）** — `backend/src/caigou/api/base_data.py:146, 213, 245, 276, 315`
基础数据响应 `exclude_none=True`，可空字段以缺省表达；供应商响应则显式返回 `attachmentId: null` 一类字段。前端已兼容，但对外契约风格不统一，建议在 API 文档中写明“缺省即 null”。

## 8. 残余风险

1. **前端测试为 MSW 级**：页面/客户端测试未与真实后端联调，契约漂移（字段名、状态码、`null`/缺省差异）只能靠类型与 mock 兜底；建议 QA 在真实环境做一次端到端导入、409、403、422 验证。
2. **`If-Match` 与 `ETag` 的隐式耦合（偏差 1）**：客户端以响应体 `version` 代替 `ETag` 头。当前服务端两者同源；若后续引入弱 `ETag` 或改变版本语义，需同步修改前端，建议在设计/契约中显式声明该等价关系。
3. **事务与提交职责分散（MINOR-1）**：当前正确，但后续若在 service 外层组合多步写入，可能出现提前提交或误回滚；返工时同步评估。
4. **性能与体积（实现报告 §7.5 记录，本审查未复测）**：antd 相关测试较慢、Vite 产物体积约 1.48 MB。不属本 Spec 功能缺陷，建议在后续性能任务处理。
5. **远端共享风险**：本次仅本地只读审查；`manifest.toml` 已有非本审查产生的未提交修改，合并前需由经理确认其来源与内容。

**QA 建议**：建议进入 QA；QA 需在 `e04e724`（或其后仅元数据提交）上独立复跑后端/前端门禁，并重点验证真实环境下的导入原子性、并发重复提交、组织越权 403/404 与汇率精度。
