# SPEC-03-01 实现报告（基础数据与供应商后端）

| 项目 | 内容 |
| --- | --- |
| 任务号 | `SPEC-03-01` |
| revision | 3 |
| 角色 | Dev（受开发经理管理） |
| 阶段 | implementation |
| 分支 | `task/SPEC-03-01` |
| 基线 | `main` |
| 依据设计 | `docs/delivery/SPEC-03-01/design.md`（SHA-256 `df0051ae…a9f947`） |
| 依据需求 | `docs/delivery/SPEC-03-01/requirements.md`（SHA-256 `3bac93e3…f9120f`） |

## 1. 修改文件清单

新增：

- `backend/migrations/versions/20261212_0003_base.py`
- `backend/src/caigou/platform/base/__init__.py`
- `backend/src/caigou/platform/base/values.py`
- `backend/src/caigou/platform/base/models.py`
- `backend/src/caigou/platform/base/permissions.py`
- `backend/src/caigou/platform/base/importing.py`
- `backend/src/caigou/platform/base/repository.py`
- `backend/src/caigou/platform/base/service.py`
- `backend/src/caigou/platform/base/seed.py`
- `backend/src/caigou/cli/seed_base_data.py`
- `backend/src/caigou/api/base_common.py`
- `backend/src/caigou/api/suppliers.py`
- `backend/src/caigou/api/base_data.py`
- `backend/src/caigou/api/fx_rates.py`
- `backend/tests/unit/test_base_values.py`
- `backend/tests/unit/test_base_import_validation.py`
- `backend/tests/unit/test_base_permissions.py`
- `backend/tests/api/test_suppliers.py`
- `backend/tests/api/test_base_data.py`
- `backend/tests/api/test_fx_rates.py`
- `backend/tests/integration/test_supplier_import.py`
- `backend/tests/integration/test_base_migration.py`
- `backend/tests/integration/test_base_constraints.py`
- `backend/tests/integration/test_base_seed.py`
- `docs/delivery/SPEC-03-01/implementation.md`（本文件）

修改：

- `backend/src/caigou/api/router.py`（挂载供应商、基础数据、汇率路由）
- `backend/src/caigou/main.py`（启动时导入 SPEC-03 权限注册）
- `backend/src/caigou/cli/bootstrap_iam.py`（引导时导入 SPEC-03 权限注册）
- `backend/src/caigou/platform/iam/permissions.py`（角色权限扩展注册与基线合并）
- `backend/src/caigou/platform/iam/security_audit.py`（新增供应商/基础数据/汇率聚合类型）
- `backend/src/caigou/api/auth.py`（安全审计事件支持传入聚合类型，默认值不变）
- `backend/tests/conftest.py`（基础 schema 重置、CLI 子进程 `PYTHONPATH`）
- `backend/tests/api/conftest.py`（新增基础数据 API 客户端与组织夹具）
- `backend/tests/integration/test_migrations.py`（head revision 与 `base` schema 断言）
- `backend/tests/integration/test_bootstrap_iam.py`（合并后的权限与角色授权数量）
- `backend/tests/unit/test_permissions.py`（基线 + SPEC-03 扩展权限断言）

未修改：

- `docs/delivery/SPEC-03-01/requirements.md`、`design.md`、`manifest.toml`、
  `approvals.toml`
- 任务契约、`docs/specs/`、`.github/workflows/`、`tools/agent_bridge/`、前端
- 已应用迁移 `0001`、`0002`；未执行任何 Git 写操作、真实部署或生产迁移

## 2. 实现要点

### 2.1 数据库迁移

`20261212_0003_base.py` 新建 `base` schema 与 7 张表：`currency`、`uom`、
`category`、`delivery_location`、`supplier`、`supplier_contact`、
`fx_rate_reference`。约束与索引名称按设计逐项落地，包括：

- `supplier.external_id`、`supplier.code`、`fx_rate_reference.source_digest` 唯一；
- 基础数据按 `(org_id, code)` 唯一；
- 联系人主联系人部分唯一索引：`is_primary AND is_current`；
- 供应商 `synced_at DESC`、汇率 `rate_date DESC` 索引；
- `downgrade` 逆序删表并删除 `base` schema。

### 2.2 领域与持久化

- `values.py`：状态枚举、联系人匹配键、来源摘要、代码校验，以及**禁用浮点**的
  十进制字符串解析（最多 10 位整数 + 10 位小数，拒绝指数/NaN/负数/零/超精度），
  对外统一 10 位小数格式化。
- `models.py` / `repository.py`：SQLAlchemy 2.0 映射与查询仓储；供应商分页、
  排序白名单、详情、联系人锁定；基础数据按组织范围过滤；汇率查询与重复键定位。
- 供应商导入在写入前完成全部结构校验（最多 1000 家、每家最多 20 个联系人，
  必填/长度/状态/邮箱/电话、重复 `externalId`、重复联系人匹配键、多个主联系人），
  结构错误整批返回 422 且**零写入**。
- 导入写入顺序稳定（按 `externalId` 排序），使用 `FOR UPDATE` 锁定已存在供应商与
  联系人，`INSERT ... ON CONFLICT DO NOTHING` 处理并发首次插入；快照早于
  `synced_at` 的行跳过并计入 `skippedStale`。
- 联系人同步维护 `is_current`：本批未出现的联系人置为非当前，回归时复用原行；
  主联系人先清零再设置，避免部分唯一索引冲突。

### 2.3 事务、审计与错误契约

- 导入复用认证依赖在同一 `AsyncSession` 上已开启的事务，并在末尾显式提交；
  未开启事务时使用 `session.begin()`。两种路径都保证整批原子性。
  （注意：不能无条件调用 `session.begin()`，否则真实请求中认证查询已开启事务会
  触发 `InvalidRequestError`。）
- 业务审计（供应商创建/更新/状态变更/批量导入、基础数据创建/更新/启停、汇率登记）
  与业务写入同一事务落盘；拒绝访问审计通过 `DatabaseSecurityAuditSink` 独立短事务。
- 所有错误返回 `application/problem+json`；覆盖 401/403/404/409/422/428。
- 基础数据写操作使用 ETag/`If-Match` 乐观锁：缺失或非法返回 428，版本不一致返回
  409（带 `currentVersion`/`current`）。
- 组织范围：基础数据按 `Principal.org_ids` 过滤，越权读取按 404、越权写入按 403；
  `ALL_AUDIT` 只读且不能用于写入；供应商与汇率为全局数据。
- 汇率 `attachmentId` 一律拒绝（`ATTACHMENT_NOT_SUPPORTED`），实现不落附件。

### 2.4 权限

注册 `supplier:read`、`supplier:import`、`base_data:read`、`base_data:manage`、
`fx_rate:read`、`fx_rate:register` 六个权限，并在 `platform/iam/permissions.py` 增加
可幂等合并的角色权限扩展机制。`bootstrap_iam` 与 `main.py` 导入 SPEC-03 权限模块，
引导后角色权限数量由 13 增至 19；SPEC-02 既有断言已同步为合并后的期望值。

### 2.5 种子与 CLI

`seed_base_data.py` 拒绝 `production`/`prod`，在单个事务内写入币种、单位、分类、
交付地点、供应商与联系人；以自然键幂等，可重复执行。种子依赖 `seed_dev` 创建的
`ORG-HQ`、`ORG2` 组织。

## 3. 与设计的偏差

1. **导入事务复用**：设计描述为“单个数据库事务”，实现根据真实依赖链（认证与业务
   共享请求级会话）改为“若事务已存在则复用并显式提交，否则新建事务”。语义不变，
   但修复了设计未显式覆盖的会话事务冲突。
2. **汇率并发重复**：唯一约束竞争时，回滚后重新查询已存在记录以返回真实
   `existingId`；查询不到时回退随机 UUID（仅用于错误详情）。
3. **列表响应省略空值**：基础数据列表与详情统一 `response_model_exclude_none=True`，
   使单位/币种不输出不适用的组织字段，与设计字段表一致。
4. **导入错误行对齐**：`invalidRows` 保留原始数组下标；非对象元素以空对象占位，
   避免过滤后行号错位。
5. 其余接口路径、字段、状态码、排序白名单、上限值与设计一致。

## 4. 实际验证命令与结果

说明：当前 worktree 的 `backend/.venv` 为空，离线执行
`uv sync --offline --frozen` 因本机缓存缺少 `mypy==1.20.2` 而失败。因此以下命令
使用主仓库已安装依赖的虚拟环境（`uv run --directory /Users/apple/code/caigou/backend
--no-sync`），被测源码与测试均为本 worktree 的绝对路径；未修改任何依赖版本。

Ruff：

```bash
uv run --directory /Users/apple/code/caigou/backend --no-sync ruff check \
  /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/src \
  /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/tests
```

结果：`All checks passed!`。

严格 mypy：

```bash
uv run --directory /Users/apple/code/caigou/backend --no-sync mypy \
  --config-file /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/pyproject.toml \
  /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/src
```

结果：`Success: no issues found in 46 source files`。

真实 PostgreSQL 全量测试（`CAIGOU_TEST_DATABASE_URL` 指向 `caigou_test`）：

```bash
uv run --directory /Users/apple/code/caigou/backend --no-sync \
  --env-file /tmp/caigou_spec03_test.env \
  pytest -q /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/tests
```

结果：`213 passed`，仅有 1 条既有 Starlette `httpx` 弃用警告。其中专门重跑：

```bash
uv run --directory /Users/apple/code/caigou/backend --no-sync \
  --env-file /tmp/caigou_spec03_test.env pytest -q \
  .../tests/integration/test_supplier_import.py
```

结果：`7 passed`。

## 5. 覆盖证据摘要

- **迁移**：`test_migrations` 校验 head 为 `20261212_0003` 与 `base` schema 7 张表；
  `test_base_migration` 验证 `upgrade head` 与 `downgrade base` 往返可执行。
- **约束**：`test_base_constraints` 覆盖唯一键、检查约束、主联系人部分唯一索引。
- **幂等/种子**：`test_base_seed` 连续执行两次种子，计数不增长；CLI 拒绝生产环境。
- **导入**：首次导入、重复导入不重复建行、结构错误零写入、联系人停用/回归、
  并发同 `externalId`（两个并发请求合计 `imported=1`、`updated=1`，最终仅 1 家
  供应商/1 个联系人）、过期快照跳过、认证已开启事务时复用导入。
- **审计**：导入后 `audit.audit_event` 存在 `SUPPLIER_CREATED` 与
  `SUPPLIER_IMPORTED`；API 测试覆盖越权拒绝审计。
- **API**：供应商列表/详情/导入、基础数据 CRUD 与启停、汇率列表/详情/登记；
  403/404/409/422/428、ETag/`If-Match`、problem+json、排序与分页。
- **权限**：单元测试覆盖六项权限注册、角色扩展幂等与非法编码拒绝。

## 6. 未解决问题与风险

1. 未在本 worktree 内使用契约字面命令 `cd backend && uv run …` 执行验证（见第 4 节
   环境说明）；结果来自同一依赖环境对 worktree 源码的运行。经理在具备完整依赖
   缓存的环境可用契约命令复跑。
2. 导入为整批单事务，大批量（上限 1000 行）会持有较多行锁；当前规模符合需求，
   但超大数据量需要另行评估分批策略。
3. `ALL_AUDIT` 角色可读全部组织的基础数据但不能写；若后续需要“审计管理员可写”，
   属于需求变更。
4. 汇率重复错误在极端并发下若回滚后仍查询不到冲突行，`existingId` 为随机 UUID，
   仅影响错误详情展示，不影响 409 语义。
5. 未实现供应商门户、附件上传、自动同步、通用幂等键、成本中心/项目/报价导入及
   下游采购流程（按任务禁止范围排除）。
6. 工作区存在非 Dev 产生的 `docs/delivery/SPEC-03-01/manifest.toml` 修改；本次实现
   未编辑该文件，经理发布前需自行确认其内容与审批绑定。

## 7. 前端实现补充（revision 4）

本节记录 SPEC-03-01 前端垂直切片；后端实现与第 1～6 节保持不变。

### 7.1 修改文件清单（前端）

新增：

- `frontend/src/shared/api/suppliers.ts`（供应商列表/详情/导入，422 逐行错误解析）
- `frontend/src/shared/api/baseData.ts`（四类基础数据查询/创建/编辑/启停，If-Match）
- `frontend/src/shared/api/fxRates.ts`（汇率查询/登记，十进制字符串校验）
- `frontend/src/shared/domain/supplierStatus.ts`（状态文字与颜色映射）
- `frontend/src/app/auth/RequireAction.tsx`（动作路由守卫）
- `frontend/src/app/pages/ForbiddenPage.tsx`（403 禁用页）
- `frontend/src/app/pages/SupplierListPage.tsx`（列表、状态风险、详情联系人）
- `frontend/src/app/pages/SupplierImportPage.tsx`（JSON 文件/粘贴、成功计数、422 逐行错误）
- `frontend/src/app/pages/BaseDataPage.tsx`（类别/单位/币种/地点通用维护页）
- `frontend/src/app/pages/FxRatesPage.tsx`（汇率查询与登记）
- 对应测试：`shared/api/{suppliers,baseData,fxRates}.test.ts`、
  `app/auth/RequireAction.test.tsx`、`app/navigation.test.ts`、
  `app/pages/{SupplierListPage,SupplierImportPage,BaseDataPage,FxRatesPage}.test.tsx`
- MSW 夹具：`test/fixtures/{suppliers,baseData,fxRates}.ts`

修改：

- `frontend/src/app/navigation.tsx`（`requiredAction` 字段与嵌套路径高亮）
- `frontend/src/app/layout/AppLayout.tsx`（按 `allowedActions` 过滤菜单；新增测试）
- `frontend/src/app/router.tsx`（7 条基础数据路由，均由 `RequireAction` 守卫）
- `frontend/src/shared/api/types.ts`（`isApiError` 运行时收窄）
- `frontend/src/test/mocks/handlers.ts`（供应商、基础数据、汇率查询与写入夹具）

未修改：后端、迁移、需求、设计、任务契约、Spec、workflow、bridge、交付元数据；
未执行 commit/push/merge/force push。

### 7.2 实现摘要

- **API client**：供应商与基础数据查询只拼接设计白名单参数，不发送
  `orgId/deptId`；基础数据编辑与启停发送 `If-Match: "<version>"`；汇率
  `rate` 全链路保持字符串，`attachmentId` 不写入请求体。
- **供应商列表**：关键词、状态、分页与排序；状态以文字展示
  “启用 / 停用（不得用于新邀请）/ 黑名单（不得邀请和授标）”，并提示快照来源与
  `syncedAt`；详情抽屉展示编码、外部 ID、统一编码、版本、联系人与主联系人。
  导入入口仅由 `supplier:import` 控制。
- **供应商导入**：仅接受 ≤10 MB 的 `.json` 文件或粘贴 JSON；客户端只做可解析、
  `syncedAt`、非空 `suppliers` 的 UX 校验。成功显示 `batchId/imported/updated/
  skippedStale` 与警告并失效供应商查询；422 显示 `ProblemAlert`、逐行错误表
  （行号、外部 ID、字段、原因、代码）及“整批未写入”提示，不显示部分成功。
- **基础数据页**：单一 `BaseDataPage` 按 `type` 配置列、表单和请求；默认
  `status=ACTIVE`，开关切换 `ALL`；编码与组织创建后只读；`precision`/`minorUnit`
  使用整数输入（0..6 / 0..4）；新增组织选项仅来自 `/me.organizations`；
  编辑/启停仅在 `base_data:manage` 时显示。409 `VERSION_CONFLICT` 重新拉取详情
  并回填表单，`DUPLICATE_CODE` 定位到编码字段，422 字段错误映射到表单。
- **汇率页**：列表原样展示字符串 `rate`；登记币种下拉来自
  `/base-data/currencies?status=ACTIVE`，汇率使用 `Input` 与
  `^\d{1,10}(\.\d{1,10})?$` 及“大于 0”字符串校验，不使用
  `InputNumber/Number()/parseFloat`；日期 `DatePicker` 输出 `YYYY-MM-DD`；
  不展示附件控件，请求体不含 `attachmentId`；`DUPLICATE_RATE_REFERENCE`
  显示已存在记录 ID。
- **权限与错误**：新增 `RequireAction`，缺少动作时渲染 `ForbiddenPage` 且不挂载
  页面、不发起请求；所有写按钮由 `ActionButton` + `allowedActions` 控制；
  统一 `ProblemAlert` 展示 `title/detail/code/traceId`；401 仍由现有 client 清理会话。

### 7.3 实际验证命令与结果

前端依赖目录在 worktree 中缺失，先执行 `pnpm install --frozen-lockfile`
（pnpm 10.28.2，复用本地 store，未修改依赖版本或 lockfile）。

说明：直接执行契约字面命令 `cd frontend && pnpm …` 会被本机 shell profile 的
gvm 初始化拦截（`GVM_ROOT not set`）；因此改用 Python `subprocess` 以
`cwd=frontend` 执行等价的 `pnpm` 命令。执行的仍是同一 `package.json` 脚本。

| 命令（等价于 `cd frontend && …`） | 结果 |
| --- | --- |
| `pnpm lint` | 通过，无输出 |
| `pnpm typecheck` | 通过，`tsc -b` 无错误 |
| `pnpm test` | 通过：26 个测试文件、156 个测试（基线 17/104，新增 9 个文件、52 个测试） |
| `pnpm build` | 通过；仅保留 Vite 单 chunk >500 kB 的体积提示 |

新增测试覆盖：供应商状态文字（非仅颜色）、导入成功计数、422 逐行错误与整批提示、
本地 JSON 校验、汇率字符串与指数记法拦截、无附件控件、基础数据默认 `ACTIVE`/
`ALL`、`If-Match`、409 冲突刷新、动作菜单与路由守卫、组织参数不外发。

### 7.4 与设计的偏差

1. **If-Match 版本来源**：使用详情/列表响应中的 `version` 组装
   `If-Match: "<version>"`，未解析响应 `ETag` 头（现有 `apiRequest` 不暴露头）。
   与后端 ETag 契约语义一致。
2. **状态动作 409 刷新方式**：编辑表单冲突会重新拉取详情并回填；列表内
   “停用/启用”冲突采用失效列表查询并提示，不单独打开详情（该页无详情视图）。
3. **供应商详情抽屉**：除设计要求的联系人、主联系人与风险说明外，额外展示编码、
   外部 ID、统一编码、版本和同步时间，便于核对快照。
4. **菜单动作过滤范围**：仅 SPEC-03 新增菜单项声明 `requiredAction`；既有
   “IAM 用户”菜单保持原行为，避免改变 SPEC-02 已验收的导航语义。
5. 文件选择使用原生 `<input type="file">`（`.json`、≤10 MB），未引入 antd
   `Upload` 的额外状态与上传行为；交互结果与设计一致。
6. 其余路由、字段、权限动作、状态码与错误展示按设计 §6 实现。

### 7.5 未解决问题与风险

1. 未执行真实浏览器/后端联调；页面测试使用 MSW 夹具，夹具按设计契约编写，
   后端若偏离契约不会被前端测试发现。
2. 基础数据与汇率用例需要操作 antd 下拉和日期面板，单测耗时较长（部分用例
   6～10 秒），已为相关用例设置 20 秒超时；CI 机器过慢时仍需关注稳定性。
3. Vite 构建仍提示单个 chunk 约 1.48 MB（antd 全量打包），不影响门禁；
   后续可引入路由级代码分割。
4. 导入页客户端校验仅为 UX 级，服务端仍为唯一权威；未知供应商状态会原样展示，
   不会静默当作启用。
5. 按 Q4/任务禁令，本期未实现汇率附件上传，页面与请求均不涉及附件。

## 8. 基础数据乐观锁并发修复（revision 6）

本节记录经理独立复核发现的 `MAJOR` 并发丢失更新缺陷的根因、修复与回归证据；
第 1～7 节的既有实现与验证结论在本次修复前仍然成立。

### 8.1 修改文件清单

修改：

- `backend/src/caigou/platform/base/repository.py`（新增 `lock_base_entity`）
- `backend/src/caigou/platform/base/service.py`（编辑与启停改为锁定后校验版本）

新增：

- `backend/tests/integration/test_base_concurrency.py`（真实 PostgreSQL 并发回归）

未修改：需求、设计、前端、迁移、任务契约、Spec、workflow、bridge、交付元数据；
未执行 commit/push/merge/force push。

### 8.2 根因

旧实现 `update_base_data` / `change_base_data_status` 只做普通查询
（`repository.py` 的 `get_base_entity` 相当于 `SELECT ...`），随后在 Python 中比较
`entity.version != expected_version`，再递增版本并提交。该“先读后判再写”不是原子操作：

- 两个并发事务都能在对方提交前读到同一版本 `1`，都通过版本检查；
- 两者先后 `UPDATE` 同一行，后提交者覆盖先提交者；
- 最终 `version = 2`，两次请求都返回成功，`VERSION_CONFLICT` 契约被破坏。

在 PostgreSQL `READ COMMITTED` 下，普通 `SELECT` 不受行锁阻塞，因此旧实现必然
可以复现该丢失更新。

### 8.3 修复方式

采用契约允许的“行锁 + 锁定后校验版本”方案，不使用全表串行化、进程内锁，
也不降低组织范围检查：

1. 先执行原有普通查询，完成存在性与对象级组织范围检查（越权仍返回 404，
   且不会提前持有写锁）。
2. 通过新增的 `BaseRepository.lock_base_entity` 执行
   `SELECT ... FOR UPDATE` 并 `populate_existing()`，重新读取实体。
   - `READ COMMITTED` 下若另一事务已锁定该行，本次读取会等待其提交或回滚；
   - 等待结束后 PostgreSQL 重新评估并返回最新已提交行（含新 `version`）；
   - `populate_existing()` 确保 ORM 身份映射中的旧属性被刷新。
3. 使用锁定读取后的 `entity.version` 与 `expected_version` 比较：
   - 不一致：在持锁事务内读取当前快照并抛出 `VersionConflictError`（API 映射为
     409 `VERSION_CONFLICT`，携带正确 `currentVersion` 与摘要），随后事务回滚，
     **不写业务审计、不产生部分更新**；
   - 一致：唯一成功方继续更新字段/状态、`version + 1`、写审计并提交。
4. 编辑与启停两个用例使用同一模式；API 路径、字段、错误码、审计动作均未改变。

同一 `expected_version` 的并发写因此只能在行锁上串行，第二个提交者必然读到
被递增后的版本并返回 409。

### 8.4 并发回归测试设计

`backend/tests/integration/test_base_concurrency.py` 使用两个独立的
`AsyncSession`（各自从同一 `create_async_engine` 工厂获取连接）执行服务方法：

- 先由独立的第三方 `asyncpg` 连接 `BEGIN` 并对目标行 `SELECT ... FOR UPDATE`，
  强制两个写请求在各自读取后停在写/锁阶段；
- 轮询 `pg_locks` 中未授予的锁，确认两个事务均已阻塞后再释放第三方锁，
  避免用固定 `sleep` 造成时序不稳定；
- 随后 `asyncio.gather` 收集两个结果。

覆盖用例：

1. **并发编辑**：两个会话都以 `expectedVersion = 1` 将名称分别改为“更新A”“更新B”。
   断言恰好一个成功、一个 `VersionConflictError`；冲突方 `current.version == 2`
   且内容为成功方值；数据库最终 `version = 2`、名称等于成功方；业务审计
   `BASE_DATA_UPDATED` 恰好 1 条。
2. **并发状态动作**：两个会话都以 `expectedVersion = 1` 执行 `deactivate`。
   断言恰好一个成功、一个 `VersionConflictError`；最终 `version = 2`、状态为
   `INACTIVE`；业务审计 `BASE_DATA_STATUS_CHANGED` 恰好 1 条（版本只增加一次）。
3. **越权仍被拦截**：使用不包含目标组织的 principal 编辑，断言返回
   `ResourceNotFoundError(out_of_scope=True)`，版本与内容不变、无业务审计。

### 8.5 旧实现失败 / 新实现通过证据

修复前（旧实现）先运行上述测试文件，结果为 `FF.`（越权用例本就通过），
两个并发用例均失败：两个请求都返回成功，两个结果都是 `version=2` 的
`BaseDataRow`（编辑用例分别为“更新A”“更新B”），即真实丢失更新；断言
`len(successes) == 1` 失败，直接复现经理用 PostgreSQL 报告的现象。

修复后同一测试文件运行结果：`3 passed`。

### 8.6 实际验证命令与结果

环境说明：本 worktree 的 `backend/.venv` 为空，仍使用主仓库已安装依赖的虚拟环境，
通过 `--no-sync` 运行；pytest 的 `pythonpath = ["src"]` 以 worktree 的
`pyproject.toml` 为根，加载的是本 worktree 源码（旧实现失败、修复后通过的对照
已证明这一点）。未修改任何依赖版本。

```bash
uv run --directory /Users/apple/code/caigou/backend --no-sync ruff check \
  /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/src \
  /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/tests
```

结果：`All checks passed!`

```bash
uv run --directory /Users/apple/code/caigou/backend --no-sync mypy \
  --config-file /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/pyproject.toml \
  /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/src
```

结果：`Success: no issues found in 46 source files`。

```bash
uv run --directory /Users/apple/code/caigou/backend --no-sync \
  --env-file /tmp/caigou_spec03_test.env \
  pytest /Users/apple/.codex/worktrees/SPEC-03-01/caigou/backend/tests
```

结果：`216 passed, 1 warning in 32.89s`（修复前为 213；新增 3 条并发/越权用例），
仅保留既有 Starlette `httpx` 弃用警告。

### 8.7 残余风险

1. `SELECT ... FOR UPDATE` 会在同一行上串行化并发写：高竞争时后到请求排队等待，
   属预期行为；作用域仅为单个资源行，未使用表级或全局锁。
2. 版本校验的正确性依赖锁定读取后的最新版本。先行的普通查询只用于存在性与
   组织范围检查；若后续有人在“范围检查”和“锁定”之间插入业务写入，需要重新评估。
3. 方案依赖 PostgreSQL `READ COMMITTED` 语义。若将来把隔离级别改为
   `REPEATABLE READ`，被阻塞的锁定读取会以 `40001` 序列化失败中止，而不是读取
   新版本；届时需要增加重试或改用带 `WHERE version = :expected` 的条件更新。
4. 冲突方在持锁事务内读取当前快照后立即回滚，持锁时间很短；未观察到额外风险。
5. 并发测试通过 `pg_locks` 判断两个事务已阻塞，依赖测试库连接具备正常的
   `pg_locks` 可见性，且连接池至少可提供 2 个连接（默认满足）。
