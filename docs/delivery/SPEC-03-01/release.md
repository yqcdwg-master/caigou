# SPEC-03-01 发布清单与回滚方案（基础数据与供应商）

| 项目 | 内容 |
| --- | --- |
| 任务号 | `SPEC-03-01` |
| Revision | 13 |
| Spec | `SPEC-03-base-data-and-suppliers` |
| 阶段 | 发布准备（release，前端汇率用例确定性交互改造与证据补齐复测） |
| 角色 | QA（受开发经理管理） |
| 日期 | 2026-12-13 |
| 发布模式 | **dry-run**（本轮固定，不触发真实生产部署） |
| 关联测试报告 | `docs/delivery/SPEC-03-01/test-report.md` |

> 本文只提供发布前检查、dry-run 步骤、回滚方案、监控项与 go/no-go **建议**；是否上线由用户决定，QA 不代替经理或用户做决定。所有步骤仅限本地/测试环境，禁止连接生产库或执行真实部署。

## 1. 发布前检查

| # | 检查项 | 通过标准 | 当前状态 |
| --- | --- | --- | --- |
| 1 | 任务状态 | `manifest.toml` 为 `IN_QA`，进入发布审批后应为 `RELEASE_APPROVED` | 前端 CI 失败后 `release` 审批已按制度失效，本次复测完成后需重新审批（状态由经理维护） |
| 2 | 代码审查 | `code-review.md` 结论 `PASS`，无未解决 `BLOCKER`/`MAJOR` | PASS（revision 7） |
| 3 | 测试报告 | `test-report.md` 结论为通过，AC-01～AC-09 均有证据 | 通过（revision 9 复测见测试报告 §7） |
| 4 | 后端门禁 | Ruff、严格 mypy、全量 pytest（真实 PostgreSQL）通过 | Ruff 通过；mypy 46 文件通过；216 用例通过 |
| 5 | 前端门禁 | `pnpm lint`/`typecheck`/`test`/`build` 通过 | revision 9：四项全部通过；26 文件/156 用例；`FxRatesPage` 单文件连续 5 次全绿 |
| 6 | 迁移 | 新增 revision `20261212_0003`，`down_revision=20261212_0002`，未修改已应用迁移 `0001/0002` | 符合 |
| 7 | 迁移往返 | 空库/测试库 `upgrade head` → `downgrade 20261212_0002` → `upgrade head` 可执行 | dry-run 通过 |
| 8 | 权限引导 | `bootstrap_iam` 合并 SPEC-03 六项权限与角色授权，角色权限数 13→19，幂等 | dry-run：`role_permissions=19 created=19`，重跑 created=0 |
| 9 | 种子安全 | `seed_base_data` 幂等，且 `prod`/`production` 拒绝执行 | dry-run：二次 created=0；production 返回码 2 并拒绝 |
| 10 | 变更路径 | PR 仅含允许路径，不含密钥、生产配置、`.env`、`.agent-bridge/`、无关改动 | 此次修复已随 `a91e483` 发布，测试代码改动仅 `frontend/src/app/pages/FxRatesPage.test.tsx`；合并前仍需经理确认 |
| 11 | 审批绑定 | `approvals.toml` 的 `commit_sha` 等于 manifest `head_sha`（代码提交 `H1`），且允许 PR head 为 `H1` 或紧邻的纯元数据提交 `H2` | 待经理重新执行 `run-release-check` |
| 12 | 必需检查 | `backend`、`frontend`、`agent-bridge`、`delivery-gate` 全部通过 | 待重新推送后的 CI |
| 13 | 工作区干净 | 无生产代码/测试工作区改动；`manifest.toml` 元数据变更来源经经理确认 | 测试修复已随 `a91e483` 发布；发布后工作区干净，仅剩 bridge 编排对 `manifest.toml` 的元数据改动（非 QA 写入） |
| 14 | 发布模式 | `release_mode = "dry-run"` | 符合 |

## 2. Dry-run 步骤

所有 dry-run 步骤仅在本地/测试环境执行，使用测试库（库名以 `_test` 结尾）；**禁止对生产库运行 `seed_dev`/`seed_base_data`**。以下记录本次 QA 实际 dry-run 的结果。

### 2.1 迁移升级 / 回滚演练

在 `backend/` 目录、`CAIGOU_DATABASE_URL` 指向测试库（`caigou_test`）执行：

| 步骤 | 命令 | 预期结果 | 实际结果 |
| --- | --- | --- | --- |
| 1 | `uv run alembic current` | 输出当前 head `20261212_0003 (head)` | `20261212_0003 (head)` |
| 2 | `uv run alembic upgrade head` | 成功（幂等，无变更） | 退出码 0 |
| 3 | `uv run alembic downgrade 20261212_0002` | 逆序删除 `base` schema 7 张表，不触碰 `iam/audit/ops` | 退出码 0 |
| 4 | `uv run alembic upgrade head` | 重新创建 `base` schema 与 7 张表 | 退出码 0 |
| 5 | `uv run alembic current` | 输出 `20261212_0003 (head)` | `20261212_0003 (head)` |

说明：本次 dry-run 用主仓库已安装依赖的虚拟环境对 worktree 迁移执行（`cwd=<worktree>/backend`，`PYTHONPATH=src`，`CAIGOU_DATABASE_URL` 指向 `caigou_test`），未修改迁移文件，未连接生产库。

### 2.2 权限引导与种子双跑

在测试库执行（`CAIGOU_ENVIRONMENT=local`）：

| 步骤 | 命令（模块） | 预期结果 | 实际结果 |
| --- | --- | --- | --- |
| 1 | `python -m caigou.cli.bootstrap_iam` | 写入角色与权限；二次执行 created=0 | `roles=8 role_permissions=19`，退出码 0 |
| 2 | `CAIGOU_ENVIRONMENT=local python -m caigou.cli.seed_dev` | 幂等写入组织/部门/用户 | 退出码 0（组织已存在 created=0，其余按需创建） |
| 3 | `CAIGOU_ENVIRONMENT=local python -m caigou.cli.seed_base_data`（首次） | 写入 CNY/USD/EUR、PCS/KG/SET/HOUR、类别/地点、3 家脱敏供应商 | `currencies_created=3 uoms_created=4 categories_created=4 delivery_locations_created=3 suppliers_created=3 contacts_created=3` |
| 4 | `CAIGOU_ENVIRONMENT=local python -m caigou.cli.seed_base_data`（二次） | 全部 `*_created=0`，计数不增长 | 全部 created=0，退出码 0 |
| 5 | `CAIGOU_ENVIRONMENT=production python -m caigou.cli.seed_base_data` | 拒绝执行、非零退出、不写库 | 退出码 2，stderr 含“拒绝” |

### 2.3 应用与前端构建冒烟

| 步骤 | 命令 | 预期结果 | 实际结果 |
| --- | --- | --- | --- |
| 1 | 后端启动 | `uv run uvicorn caigou.main:app --port 8000` 可启动 | 未启动（以全量 API 测试替代，见测试报告 §4） |
| 2 | 就绪检查 | `GET /api/v1/health/ready` 返回 `revision=20261212_0003` | 由 `test_health`/迁移用例覆盖（通过） |
| 3 | 前端构建 | `pnpm build` 成功产出 `dist/` | 通过（仅 chunk >500 kB 提示） |
| 4 | 前端门禁 | `pnpm lint`/`typecheck`/`test` | 全部通过（156 用例） |

### 2.4 API 冒烟建议（合并后由经理/QA 在本地真实联调执行）

- 以具备 `supplier:import` 的账号导入一份合法 JSON：预期 `imported>=1`，列表/详情可见联系人、状态与 `syncedAt`。
- 重复导入同批：预期 `imported=0`、`updated>=1`，供应商/联系人不重复。
- 导入含空 `externalId` 或非法 `status` 的批次：预期 422 `VALIDATION_FAILED`、逐行错误、整批零写入。
- 基础数据编辑使用过期 `If-Match`：预期 409 `VERSION_CONFLICT` 且返回 `currentVersion`；并发两次同版本写入预期恰好一个成功。
- 无 `base_data:manage` 账号调用写接口：预期 403 `ACCESS_DENIED`，页面不显示入口。
- 登记汇率 `"7.1234"`：预期返回 `"7.1234000000"`、`attachmentId=null`；重复同币种对/日期/来源预期 409 `DUPLICATE_RATE_REFERENCE`。

## 3. 回滚方案

### 3.1 回滚触发条件

- 上线后发现 `BLOCKER`/`MAJOR` 缺陷（如基础数据并发丢失更新、导入产生半批数据、越权读写、汇率精度失真），且无法在发布窗口内热修。
- 迁移导致就绪检查失败或 `base` schema 不可用，影响既有 IAM/登录。
- 权限引导错误导致动作不可用或过度授权且无法快速纠正。

### 3.2 回滚步骤（仅限开发/测试环境演练；生产需另行授权）

1. **应用回滚**：撤销/回退本次合并到 `main` 的任务提交，重新部署上一稳定版本；确认 `/api/v1/health/ready` 恢复为上一 revision。
2. **数据库回滚**（破坏性，非生产演练）：
   ```bash
   cd backend
   uv run alembic downgrade 20261212_0002
   ```
   - 逆序删除 `base` 7 张表并 `DROP SCHEMA base`；不触碰 `iam/audit/ops`。
   - 会丢失本 Spec 基础数据；**生产环境不得直接执行**，真实生产回滚必须走独立发布任务与备份恢复方案。
3. **权限/种子**：回滚后如需恢复登录，按上一版本重新 `bootstrap_iam`、`seed_dev`；`seed_base_data` 仍禁止在生产执行。
4. **验证**：`alembic current` 恢复为 `20261212_0002`；`GET /api/v1/health/ready` 就绪；核心 IAM 登录/`/me` 正常；无本 Spec 新表残留。

### 3.3 回滚演练结果（dry-run）

在上述测试库执行 `downgrade 20261212_0002` 后 `upgrade head` 往返均成功，证明迁移可逆；本次未执行任何真实生产回滚。

### 3.4 数据保障

- 生产上如已写入业务基础数据，回滚前必须完成 `base` schema 备份（逻辑导出或快照），并评估数据丢失影响。
- `base` 数据被下游 Spec 通过稳定编码/ID 引用；回滚会使其不可用，需与下游同步停用相关功能。

## 4. 监控与责任人

角色分工（不写真实人名）：

| 监控项 | 指标/告警 | 关注角色 |
| --- | --- | --- |
| 服务健康 | `/health/ready` 返回 `revision=20261212_0003`；`/health/live` 正常 | 运维（平台）/Dev |
| API 错误率 | 5xx `INTERNAL_ERROR`、problem+json 错误比例突增 | Dev / 运维 |
| 权限拒绝 | 403 `ACCESS_DENIED`/`DATA_SCOPE_DENIED`、404 `OUT_OF_SCOPE` 审计量异常 | TL / 安全审计责任人 |
| 并发冲突 | 409 `VERSION_CONFLICT`、`DUPLICATE_CODE`、`DUPLICATE_RATE_REFERENCE` 频率；数据库行锁等待/阻塞 | Dev / DBA（运维） |
| 供应商导入 | `imported`/`updated`/`skippedStale`/`warnings` 计数、422 逐行错误量、批次耗时 | QA / Dev |
| 汇率精度 | 返回 `rate` 与输入在 10 位精度内一致；异常 422（超精度/非法格式） | Dev / 财务业务代表 |
| 审计完整性 | `audit.audit_event` 中 `SUPPLIER_*`、`BASE_DATA_*`、`FX_RATE_REGISTERED`、`AUTHZ_*` 写入成功且无敏感信息 | 安全审计责任人 / TL |
| 种子与迁移 | 迁移版本、`bootstrap_iam` 幂等、禁止生产执行开发种子 | 经理 / 运维 |
| 前端可用性 | 页面加载、动作按钮按 `allowedActions` 展示、problem+json 可读 | 前端 Dev / QA |

告警阈值建议由运维结合基线设定；任何 `BLOCKER`/`MAJOR` 类监控异常应触发回滚评估（见 §3.1）。

## 5. 上线建议

- **建议：go（建议上线 / 执行 dry-run 与合并）**，但**这不是上线决定**。
- 依据：测试报告结论为通过；后端 216 用例、前端 156 用例、Ruff/mypy/前端四门禁与迁移/种子 dry-run 全部通过；AC-01～AC-09 均有自动化证据；无 `BLOCKER`/`MAJOR`。
- 条件与前提：
  1. 用户明确 `批准上线` 后，经理执行 `run-release-check` 并将 manifest 置为 `RELEASE_APPROVED`。
  2. 合并前完成一次本地真实前后端联调（导入、403、409、422）。
  3. 确认工作区 `manifest.toml` 元数据变更来源正确、审批哈希与提交绑定一致。
  4. 发布仅执行 `dry-run`；真实生产部署、生产库迁移与真实回滚需用户另行明确授权，并建立独立发布任务。
- 若上述任一条件不满足，或合并前出现新的 `BLOCKER`/`MAJOR`，建议 no-go，退回相应角色返工，测试与发布审批随之失效。

### 5.1 Revision 9 前端测试稳定性修复说明

- **背景**：PR #6 在 push `6b52a6c`（仅发布审批元数据）后，`frontend` CI 连续两次在 `FxRatesPage.test.tsx` 的 `非法汇率（指数记法）被客户端拦截` 与 `登记请求的 rate 为字符串且不包含 attachmentId` 两个用例失败，断言 `aria-expanded` 期望 `true`、实际 `false`。
- **根因**：`selectOption` 用 `userEvent.click` 打开 antd 6 `Select`；antd 在 selector 容器的 `mousedown` 上展开，CI 的 jsdom 下 `userEvent` 指针事件序列偶发未可靠驱动该路径，1 秒 `waitFor` 超时后下拉未展开。属测试交互时序不稳定，非产品断言失效。
- **修复**：仅改测试辅助函数，打开下拉改用 `fireEvent.mouseDown(combobox)`，保留 `waitFor` 展开/关闭等待与选项点击；无固定 `sleep`、未放大超时、业务断言不变；未改生产代码。
- **复测**：`FxRatesPage.test.tsx` 单文件连续 5 次全部通过（每次 4/4）；前端全量 `lint`/`typecheck`/`test`/`build` 全部通过（26 文件/156 用例，测试 22.53s）。详见 `test-report.md` §7。
- **残余风险**：修复针对 antd 下拉的测试交互层；后续若升级 antd 或改用 `userEvent` 指针事件，需重新确认展开方式。该修复依赖真实 DOM 事件冒泡，已在 jsdom 稳定复跑验证，但真实浏览器行为不在本轮自动化覆盖内。此变更使既有 `release` 审批失效，发布前必须重新审批并重新通过 CI。

### 5.2 发布模式声明

本轮 `release_mode` 仍为 **`dry-run`**。上述修复、复测与建议均未触发任何真实生产部署、生产库迁移或真实回滚；生产操作需用户另行明确授权。

### 5.3 Revision 10 提交状态校正

- 本节仅校正 revision 9 发布清单中关于测试修复提交状态的过期表述，并补充提交证据；未重新运行测试、未修改测试或生产代码，门禁数字沿用 revision 9（前端 26 文件/156 用例、`FxRatesPage` 单文件连续 5 次各 4/4）。
- 测试修复已由经理发布为 `a91e48370d2a46f2676aeea86708b2099e45d09d`（`test(base): stabilize FX rate select interaction`），`git show --stat a91e483` 显示仅修改 `frontend/src/app/pages/FxRatesPage.test.tsx`、`docs/delivery/SPEC-03-01/test-report.md`、`docs/delivery/SPEC-03-01/release.md`、`docs/delivery/SPEC-03-01/manifest.toml`（4 文件、+102/-17）。
- 发布后工作区干净，仅剩 bridge 编排对 `manifest.toml` 的元数据改动（非 QA 写入）；无生产代码或测试代码的工作区改动。
- **测试结论仍为通过（PASS）**；`release` 审批已失效，**待用户重新 `批准上线`** 后由经理重新执行 `run-release-check`；`release_mode` 仍为 `dry-run`。

### 5.4 Revision 11 前端汇率用例确定性交互改造

- **背景与 CI 事实**：PR #6 在 `ad2641f` 上 `frontend` CI 仍失败，CI run 编号 `49041891411`；`frontend/src/app/pages/FxRatesPage.test.tsx` 的 `非法汇率（指数记法）被客户端拦截，不发送请求` 与 `登记请求的 rate 为字符串且不包含 attachmentId` 两条用例均以 `Test timed out in 20000ms`（20 秒超时）失败。根因是测试仍大量使用 `userEvent` 的 `type/click` 慢路径，在 CI 的 jsdom 下执行过慢。
- **改造**：仅改测试文件，全部表单交互改为确定性 `fireEvent`——`Select` 用 `fireEvent.mouseDown` 展开、选项用 `fireEvent.click`、文本输入用 `fireEvent.change`、日期用 `mouseDown` + `change` + `keyDown(Enter)` + `blur`、按钮用 `fireEvent.click`；删除 `userEvent` 导入及全部 `user.type`/`user.click`。无固定 `sleep`、未放大 20 秒超时、未跳过用例，两条业务断言不变；未改生产代码。
- **复测**：`FxRatesPage.test.tsx` 单文件连续 5 次全部通过（每次 4/4），耗时 11.15s / 10.80s / 10.71s / 11.15s / 11.15s，较改造前约 17～18 秒明显下降；前端全量 `lint`/`typecheck`/`test`/`build` 全部通过（26 文件/156 用例，测试 18.64s；构建产物 `index-V1h0tA31.js`，仅 chunk >500 kB 提示）。详见 `test-report.md` §9。
- **等价执行说明**：本机 `pnpm` corepack shim 指向缺失版本、`cd` 触发 GVM 钩子错误，故从仓库根目录以 `eslint --config`、`tsc -b frontend`、`vitest run --root frontend`、`vite build frontend` 执行 `package.json` 同一脚本；未修改脚本、依赖或 lockfile。
- **发布模式**：本轮 `release_mode` 仍固定为 `dry-run`，未触发任何真实生产部署、生产库迁移或真实回滚；生产操作需用户另行明确授权。
- **审批状态**：本次测试与证据更新使既有 `release` 审批失效，**待用户重新明确 `批准上线`** 后由经理重新执行 `run-release-check` 并重新通过 CI（`backend`、`frontend`、`agent-bridge`、`delivery-gate`）。QA 不决定上线。

### 5.5 Revision 12 DatePicker 弹层与 antd 动效开销消除

- **第二次 CI 事实**：revision 11 的 `fireEvent` 改造发布为 `5af4313` 后，`frontend` CI 在 run `49042951498` 仍失败；`FxRatesPage.test.tsx` 文件耗时 42.73 秒，`非法汇率（指数记法）被客户端拦截，不发送请求` 18.71 秒勉强通过、`登记请求的 rate 为字符串且不包含 attachmentId` 20.09 秒 `Test timed out in 20000ms` 超时。失败原因转为 DatePicker 弹层与 antd 动效在慢速 CI 上被放大。
- **针对性优化（仅测试包装与交互）**：`renderPage` 用 `ConfigProvider theme={{ token: { motion: false } }} wave={{ disabled: true }}` 关闭测试内 antd 动效；`fillRateDate` 删除 `fireEvent.mouseDown(dateInput)`，不再打开日历弹层，改为 `change` + `keyDown(Enter)` + `blur` 写入并提交；下拉改用 `input[aria-label="…"]`、`.ant-select-item-option[title="…"]` 精确查询；选择后改为等待选中项 `.ant-select-content` 文本更新，不再为空等关闭动画付出固定成本。未改 `FxRatesPage.tsx` 或全局主题，无固定 `sleep`、未放大超时、未跳过用例，业务断言不变。
- **单用例耗时对比**：两个表单用例由 revision 11 的 18.71s / 20.09s 降至约 2.6～2.8s；文件总耗时由 42.73s 降至约 7～8s。
- **复测**：`FxRatesPage.test.tsx` 单文件连续 5 次全部通过（每次 4/4），文件耗时 7.98s / 7.07s / 7.16s / 7.07s / 7.24s，两个表单用例 2.60～2.76s，为 CI 20 秒超时留出充足余量。详见 `test-report.md` §10。
- **发布模式与审批**：`release_mode` 仍固定为 `dry-run`，未触发任何真实生产部署、生产库迁移或真实回滚；本次更新使既有 `release` 审批失效，**待用户重新明确 `批准上线`** 后由经理重新执行 `run-release-check` 与 CI。QA 不决定上线。

### 5.6 Revision 13 证据补齐与门禁复跑

- 本轮仅补齐测试/发布证据并复跑门禁，`FxRatesPage.test.tsx` 测试代码未再改动（已是 revision 12 定稿）。
- 审查 `git diff`：工作区改动仅 `frontend/src/app/pages/FxRatesPage.test.tsx`（测试交互优化）与 bridge 编排维护的 `manifest.toml`（非 QA 写入），无生产代码、需求、设计或依赖改动。
- 本次门禁复跑（本机实测）：单文件 4/4 通过、7.61s；全量 `vitest run` 26 个测试文件/156 个测试通过、20.64s；`lint`、`typecheck`、`build` 均退出码 0，构建产物 `dist/assets/index-V1h0tA31.js` 1481.56 kB（gzip 472.94 kB），仅 chunk >500 kB 提示。
- 历史事实保留：revision 9/10/11/12 的失败与修复记录、revision 12 的 CI run `49042951498` 均未删除。
- **测试结论仍为通过（PASS）**；`release_mode` 仍为 `dry-run`，未触发任何真实生产操作。`release` 审批已失效，**待用户重新明确 `批准上线`** 后由经理重新执行 `run-release-check` 与 CI（`backend`、`frontend`、`agent-bridge`、`delivery-gate`）。QA 不决定上线。
