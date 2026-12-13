# SPEC-04-01 实现报告

| 项目 | 内容 |
| --- | --- |
| 交付编号 | SPEC-04-01 |
| Revision | 1 |
| 阶段 | Dev 实现与自测 |
| 角色 | Dev |
| 状态 | 实现完成，待 TL 代码审查 |
| 日期 | 2026-12-14 |
| 分支 | `task/SPEC-04-01` |
| 基线 | `1187b87924f1d3465539e32362c8273f31f5b645` |

## 1. 实现结果

### T04-04 前端附件与审计

- 新增类型化附件 API，覆盖上传意图、签名 URL 直传、完成确认、元数据读取和下载授权。
- 新增类型化审计 API，覆盖组合筛选、服务端游标、二进制 CSV 下载和
  `Content-Disposition` 文件名解析。
- 新增 `AttachmentUploader`，权限读取 `/me.allowedActions`。上传状态覆盖哈希、意图、
  直传、确认、成功和失败，同一时刻只允许一个上传，失败后保留文件名、类型、大小和重试入口。
  成功状态展示服务端返回的文件名、大小、上传/扫描状态和 SHA-256。
- 新增 `AttachmentList`，展示服务端元数据；下载动作只由 `attachment:download` 控制，
  先请求授权再消费短期下载 URL。
- 新增 `/audit/events` 路由和“审计记录”导航。页面支持对象类型、对象 ID、操作人、动作和
  时间筛选，服务端游标前后翻页，详情抽屉和当前已应用筛选的 CSV 导出。
- 游标错误时保留上一页最近一次成功结果；导出动作只由 `audit:export` 控制。
- 浏览器令牌仍只由既有 OIDC 会话层保存在 `sessionStorage`。对象存储直传不附加业务
  Bearer token，签名 URL 不写入状态持久层、日志或文档。

### T04-05 集成回归与环境证据

- 新增真实 PostgreSQL API 工作流测试，覆盖上传意图、完成、绑定、授权下载、撤销、
  撤销后下载和绑定拒绝、无动作 403、跨组织 404、审计查询、CSV 导出和敏感内容排除。
- 新增显式启用的真实 MinIO 冒烟测试，只有 smoke 标志、endpoint、bucket、access key
  和 secret 同时存在时才执行。测试覆盖预签名 PUT、服务端读取和完成确认、绑定、
  预签名 GET、撤销后拒绝，并按创建时间计算精确对象键完成删除和存在性复核。
- README、SPEC-04 `tasks.md` 和本报告记录同一组实际验证结果。

## 2. 文件清单

| 范围 | 文件 |
| --- | --- |
| 客户端 API | `frontend/src/shared/api/client.ts`、`attachments.ts`、`auditEvents.ts` 及测试 |
| 附件组件 | `frontend/src/shared/ui/AttachmentUploader.tsx`、`AttachmentList.tsx` 及测试 |
| 审计页面 | `frontend/src/app/pages/AuditEventsPage.tsx` 及测试 |
| 路由导航 | `frontend/src/app/router.tsx`、`navigation.tsx` 及测试 |
| 集成测试 | `backend/tests/api/test_spec04_workflow.py`、`test_spec04_minio_smoke.py` |
| 文档 | `README.md`、`frontend/README.md`、SPEC-04 `tasks.md`、本报告 |

## 3. 实际验证

执行环境为 macOS arm64、Python 3.12、Node.js、PostgreSQL 本地测试库和真实 MinIO。
由于当前 worktree 的 UV 缓存在受限文件系统下不可用，使用 worktree `.venv` 中的等价
可执行文件；前端 pnpm 通过固定版本 Corepack CLI 执行。

| 命令/场景 | 结果 |
| --- | --- |
| `backend/.venv/bin/ruff check .` | PASS，`All checks passed!` |
| `backend/.venv/bin/mypy src` | PASS，63 个 source files 无问题 |
| SPEC-04 四个定向后端 API 文件 | PASS，23 passed |
| `backend/tests/api/test_spec04_workflow.py` | PASS，1 passed |
| 后端全量 pytest | PASS，261 collected；`260 passed, 1 skipped` |
| `backend/tests/api/test_spec04_minio_smoke.py`，显式启用 | PASS，1 passed |
| Alembic 迁移演练 | PASS，`20261213_0006 -> 20261213_0005 -> 20261213_0006` |
| `frontend/pnpm lint` | PASS |
| `frontend/pnpm typecheck` | PASS |
| 前端附件/审计定向测试 | PASS |
| 前端全量 `pnpm test` | PASS，31 files / 182 tests |
| 前端 `pnpm build` | PASS，Vite 1628 modules；仅有既有大 chunk 提示 |

默认后端全量门禁跳过的唯一用例是显式 MinIO 网络冒烟。该用例随后在
`CAIGOU_S3_SMOKE=1` 下单独执行并通过，bucket 经检查为空后删除，临时服务停止。

### TL 预审收口

- 上传成功态补齐服务端 SHA-256 展示，满足 AC-01 的哈希可见要求。
- 新增哈希失败、直传失败后不确认及网络恢复后重试测试。
- 非法游标会回退到最近成功页，保留结果、筛选条件、页码和返回操作状态；30 秒内复用已访问页
  缓存，避免回退时产生无必要网络重取。
- 新增 `apiBlobRequest` 的二进制响应与 401 会话清理定向测试。
- MinIO 清理改为按服务端 `createdAt` 和附件 ID 计算精确对象键，避免跨月或分页列表导致漏删。

## 4. 偏差与环境说明

- Docker daemon、默认 MinIO 镜像站点和镜像加速器未能拉取测试镜像。为不降低验证标准，
  使用 MinIO 官方 GitHub Release 固定社区版本
  `RELEASE.2025-04-22T22-12-26Z` 在 `localhost:9000` 启动真实 S3 兼容服务，执行同一网络
  上传和下载链路，随后清理 bucket。
- 首次迁移命令与后端全量测试并行使用同一测试库，Alembic 因并发重置失败。待全量测试
  结束后串行重跑，最终回退和再升级均成功。该失败是执行竞争，不是迁移缺陷。
- 前端测试仍会出现 Ant Design 在 jsdom 下调用未实现 `window.getComputedStyle` 的告警，
  以及既有 `act(...)` 和 Drawer 弃用告警；测试结果均为通过，本交付未修改这些既有测试基础设施。

## 5. 风险与后续

- TL 需审查完整 diff，并确认返工后的上传元数据展示、游标错误保留结果和审计链路断言。
- QA 需从精确提交重新执行全量门禁、真实 MinIO 冒烟和迁移演练，形成独立
  `test-report.md` 与 dry-run `release.md`。
- 本轮不修改已应用 Alembic revision，不执行生产部署，不记录真实凭据、签名 URL 或业务正文。
