# SPEC-03-01 发布清单与回滚方案（基础数据与供应商）

| 项目 | 内容 |
| --- | --- |
| 任务号 | `SPEC-03-01` |
| Revision | 8 |
| Spec | `SPEC-03-base-data-and-suppliers` |
| 阶段 | 发布准备（release） |
| 角色 | QA（受开发经理管理） |
| 日期 | 2026-12-12 |
| 发布模式 | **dry-run**（本轮固定，不触发真实生产部署） |
| 关联测试报告 | `docs/delivery/SPEC-03-01/test-report.md` |

> 本文只提供发布前检查、dry-run 步骤、回滚方案、监控项与 go/no-go **建议**；是否上线由用户决定，QA 不代替经理或用户做决定。所有步骤仅限本地/测试环境，禁止连接生产库或执行真实部署。

## 1. 发布前检查

| # | 检查项 | 通过标准 | 当前状态 |
| --- | --- | --- | --- |
| 1 | 任务状态 | `manifest.toml` 为 `IN_QA`，进入发布审批后应为 `RELEASE_APPROVED` | `IN_QA`（待审批） |
| 2 | 代码审查 | `code-review.md` 结论 `PASS`，无未解决 `BLOCKER`/`MAJOR` | PASS（revision 7） |
| 3 | 测试报告 | `test-report.md` 结论为通过，AC-01～AC-09 均有证据 | 通过 |
| 4 | 后端门禁 | Ruff、严格 mypy、全量 pytest（真实 PostgreSQL）通过 | Ruff 通过；mypy 46 文件通过；216 用例通过 |
| 5 | 前端门禁 | `pnpm lint`/`typecheck`/`test`/`build` 通过 | 全部通过（26 文件/156 用例） |
| 6 | 迁移 | 新增 revision `20261212_0003`，`down_revision=20261212_0002`，未修改已应用迁移 `0001/0002` | 符合 |
| 7 | 迁移往返 | 空库/测试库 `upgrade head` → `downgrade 20261212_0002` → `upgrade head` 可执行 | dry-run 通过 |
| 8 | 权限引导 | `bootstrap_iam` 合并 SPEC-03 六项权限与角色授权，角色权限数 13→19，幂等 | dry-run：`role_permissions=19 created=19`，重跑 created=0 |
| 9 | 种子安全 | `seed_base_data` 幂等，且 `prod`/`production` 拒绝执行 | dry-run：二次 created=0；production 返回码 2 并拒绝 |
| 10 | 变更路径 | PR 仅含允许路径，不含密钥、生产配置、`.env`、`.agent-bridge/`、无关改动 | 待经理在合并前确认 |
| 11 | 审批绑定 | `approvals.toml` 的 `commit_sha` 等于 manifest `head_sha`（代码提交 `H1`），且允许 PR head 为 `H1` 或紧邻的纯元数据提交 `H2` | 待经理执行 `run-release-check` |
| 12 | 必需检查 | `backend`、`frontend`、`agent-bridge`、`delivery-gate` 全部通过 | 待 CI |
| 13 | 工作区干净 | 无生产代码/测试未提交改动；`manifest.toml` 元数据变更来源经经理确认 | 仅 `manifest.toml` 元数据变更（非 QA 写入） |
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
