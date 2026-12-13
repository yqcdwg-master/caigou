# SPEC-04-01 附件组件与审计页面 发布清单

| 项目 | 内容 |
| --- | --- |
| 交付编号 | SPEC-04-01 |
| Revision | 1 |
| 阶段 | 发布准备（dry-run） |
| 角色 | QA |
| 日期 | 2026-12-14 |
| 被测代码提交 | `07a50a0e9d0bd09cab9bb470e700b2e88b0f228e` |
| 发布模式 | `dry-run` |
| 上线建议 | 条件性 GO，仅用于合并与 dry-run |

## 1. 发布范围

T04-04 交付附件上传、附件列表和审计查询页面，权限来自 `/me.allowedActions`。
T04-05 补齐 API 工作流、真实 PostgreSQL、真实 MinIO、全量回归和验收材料。

本交付没有新增生产后端代码或 Alembic revision。发布影响面是前端资源、既有后端 API
的使用路径和验收证据。`main` 上的迁移历史保持为 `20261213_0006`。

## 2. 上线前检查

- [x] 需求 `确认需求` 和设计 `确认技术方案` 已记录，审批产物哈希匹配。
- [x] TL 对完整实现 diff 给出 `PASS`。
- [x] 被测代码上 Ruff、mypy、后端全量、前端 lint、typecheck、test、build 通过。
- [x] 真实 PostgreSQL 完成 `20261213_0006 -> 20261213_0005 -> 20261213_0006`。
- [x] 真实 MinIO 完成上传、读取、下载授权、撤销和安全清理。
- [x] 审计页面定向测试连续 5 次通过。
- [x] 工作树未包含 `.venv`、`node_modules`、签名 URL、凭据或生产数据。
- [ ] 本报告和测试报告提交后的最终 Draft PR head 上，`backend`、`frontend`、
  `agent-bridge` 三项 checks 为 `SUCCESS`。
- [ ] `delivery-gate` 在审批前仅为预期未就绪失败。
- [ ] 用户明确回复 `批准上线`，经理随后记录报告哈希与代码提交绑定。
- [ ] 审批元数据提交 `H2` 上四项必需 checks 全绿。

未完成的复选框必须在合并前关闭。任一代码、测试、报告或发布清单变化都会使 `release`
审批失效。

## 3. 发布 dry-run 步骤

### 3.1 环境准备

1. 从最终审批绑定的 `H1` 创建干净检出。
2. 使用 Python 3.12 和冻结依赖启动后端。
3. 使用 Node.js 22 以上和 pnpm 10.28.2 安装冻结前端依赖。
4. 启动本地 PostgreSQL 16 的专用 `caigou_test` 数据库。
5. 使用固定 MinIO 二进制和临时隔离数据目录启动 `127.0.0.1:9000`。

预期结果：依赖版本与锁文件一致，不读取生产凭据，不连接生产数据库或生产对象存储。

### 3.2 后端 dry-run

```bash
cd backend
.venv/bin/ruff check .
.venv/bin/mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test \
  .venv/bin/pytest -o addopts="" -q
```

预期结果：静态检查无问题，全量后端为 `260 passed, 1 skipped`。跳过项必须随后通过显式
MinIO 冒烟单独执行，不能视为通过。

### 3.3 迁移 dry-run

```bash
export CAIGOU_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic downgrade 20261213_0005
.venv/bin/alembic current
.venv/bin/alembic upgrade head
.venv/bin/alembic current
```

预期结果：最终版本为 `20261213_0006 (head)`，降级只作用于本地测试库。

### 3.4 MinIO dry-run

1. 创建临时 `caigou-attachments` bucket。
2. 显式设置 `CAIGOU_S3_SMOKE=1` 和本地测试 endpoint、bucket、凭据。
3. 执行 `tests/api/test_spec04_minio_smoke.py`。
4. 以 API 或 S3 ListObjects 复核 bucket 对象数为 0。
5. 删除 bucket、停止 MinIO 并删除临时数据目录。

预期结果：冒烟为 `1 passed`，对象数为 0，bucket 可删除，报告不出现签名 URL 或凭据。

### 3.5 前端 dry-run

```bash
cd frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

预期结果：31 files / 182 tests 通过，lint、typecheck 和 build 成功。构建仅允许既有大
chunk 提示。

### 3.6 发布边界

本轮只允许构建、测试、迁移演练、回滚演练和证据归档，不执行真实生产部署、生产迁移、
DNS、证书或客户通知操作。

## 4. 回滚方案

### 4.1 触发条件

- 合并后前端构建无法启动，或附件组件、审计页面出现阻断错误。
- API 权限门禁异常，非授权用户看到附件、审计入口或导出操作。
- 审计查询、分页或 CSV 导出破坏既有后端契约。
- 合并后 checks 失败，或发现批准范围外的代码变化。

### 4.2 回滚步骤

1. 停止前端资源发布，恢复上一个已验证的静态资源版本。
2. 核对附件和审计 schema 仍为 `20261213_0006`，本交付不要求回退数据库。
3. 若 staging 必须验证迁移降级，只在专用测试或预发布库执行
   `.venv/bin/alembic downgrade 20261213_0005`，验证后重新升级到 `0006`。
4. 保留已写入附件元数据、审计事件和对象存储对象，不做物理删除。
5. 重新执行前端四项门禁、后端全量与权限负例。

### 4.3 回滚验证

- 前端旧版本可以加载登录、导航和既有业务页面。
- 后端 `/me`、附件元数据、下载授权和审计查询错误码符合既有契约。
- 撤销后的附件仍不能下载或绑定。
- 审计事件只追加，回滚不清空历史。

## 5. 监控与值守

| 项目 | 监控信号 | 异常处理 | 责任人 |
| --- | --- | --- | --- |
| 前端可用性 | 页面加载失败、资源 4xx/5xx、JavaScript 错误率 | 回滚前端静态资源 | 前端值班 |
| 会话与权限 | 401、403、`ACCESS_DENIED` 异常升高 | 检查 OIDC 会话与 `/me.allowedActions`，停止扩大发布 | 后端与安全值班 |
| 附件上传 | 上传意图、直传、完成确认失败，孤立 `PENDING` 增多 | 检查对象存储网络、CORS、大小与哈希拒绝分布 | 后端与运维值班 |
| 下载授权 | `attachment.download_denied` 异常、签名失败 | 检查主体授权、附件状态和对象存储凭证 | 后端与运维值班 |
| 审计查询 | 5xx、慢查询、游标错误、403 异常 | 检查索引与查询范围，必要时隐藏入口 | 审计与后端值班 |
| CSV 导出 | 超限、超时、下载失败 | 按有界范围限流，记录问题并转交后续异步导出 Spec | 审计与后端值班 |
| 对象存储 | bucket 可用性、对象读写错误、凭证失败 | 停止附件写入发布，保留元数据并回滚前端入口 | 运维值班 |

真实生产发布后由对应值班角色持有监控窗口。本轮 `dry-run` 不产生生产告警。

## 6. 上线建议

QA 建议为条件性 GO，仅限合并到 `main` 和发布 `dry-run`。条件如下。

1. 测试报告和本清单形成的最终 Draft PR head 上，三个代码 checks 全部成功。
2. `delivery-gate` 的失败项全部属于用户上线批准前的预期未就绪集合。
3. 用户在看到精确提交、报告哈希和 AC 覆盖后明确回复 `批准上线`。
4. 审批形成的 `H2` 上四项必需 checks 全部成功，且 `H1..H2` 只修改审批元数据。
5. PR 改为 Ready 后 `run-release-check` 通过，随后执行 squash merge。

缺少任一条件时不得合并。即使上述条件全部满足，也只授权发布 `dry-run`，不授权真实生产
部署。

## 7. 发布记录

截至本清单落盘，没有执行生产部署，没有执行生产数据库迁移，没有切换 DNS 或证书，没有
通知客户，也没有使用生产对象存储凭据。实际合并与 dry-run 结果需在用户批准后追加到交付
记录。
