# SPEC-04-01 附件组件、审计页面与集成验收 代码审查

| 项目 | 内容 |
| --- | --- |
| 交付编号 | SPEC-04-01 |
| Revision | 1 |
| 阶段 | 代码审查（code review） |
| 角色 | TL |
| 审查范围 | `1187b87924f1d3465539e32362c8273f31f5b645..b8fcd148ed444bb1d70ea42390b0e75d1b38ecb9` |
| 审查提交 | `b8fcd148ed444bb1d70ea42390b0e75d1b38ecb9` |
| 结论 | PASS |
| 日期 | 2026-12-14 |

## 1. 审查结论

实现符合已确认需求和设计。T04-04 的附件上传、列表、下载与审计查询页面可用，
T04-05 覆盖真实 PostgreSQL API 链路、迁移往返和真实 MinIO 网络冒烟。权限只读取
`/me.allowedActions`，服务端仍执行最终授权。未发现范围蔓延、越权路径、迁移修改或敏感
凭据落盘。

审查中发现的可靠性问题已在本提交前修正。当前代码、测试和文档可以进入独立 QA。

## 2. CI 门禁

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| backend | SUCCESS | PR #12 run `49179189047` |
| frontend | SUCCESS | PR #12 run `49179189053` |
| agent-bridge | SUCCESS | PR #12 run `49179189063` |
| delivery-gate | 预期未就绪 | run `49179189037`；仅因 manifest 未到 `RELEASE_APPROVED`、质量门禁待 QA、release 未批准及报告尚未生成 |

## 3. 审查维度

| 维度 | 结果 | 说明 |
| --- | --- | --- |
| 需求与设计一致性 | 通过 | 可复用附件组件、审计页面、筛选、游标分页、CSV 导出和集成证据均按批准方案实现 |
| 正确性与边界 | 通过 | 上传状态机覆盖哈希、意图、直传、确认、失败和重试；非法游标回退最近成功页 |
| 权限与数据范围 | 通过 | 创建、下载、审计查询、导航和导出门禁均来自 `allowedActions`；API 负责最终授权 |
| 并发与幂等 | 通过 | 同步 ref 阻止重复上传；完成确认沿用后端幂等语义；工作流测试覆盖撤销和重复访问边界 |
| 存储与敏感信息 | 通过 | 签名 URL 直传不携带业务令牌，不写持久层或报告；MinIO 清理按精确对象键复核 |
| 审计与导出 | 通过 | CSV 只消费服务端结果，超限和 403 保留页面状态；工作流断言导出留痕和正文/签名地址排除 |
| 迁移 | 通过 | 未新增或修改 revision；真实 PostgreSQL 完成 `0006 -> 0005 -> 0006` |
| 测试确定性 | 通过 | 定向审计页面连续 5 次通过；移除了无必要回退重取和固定等待依赖 |
| 范围与可维护性 | 通过 | 未实现业务页面、异步导出、真实生产存储或生产部署；新增模块边界清晰 |

## 4. 审查中发现并已修复

| 编号 | 严重级别 | 文件与位置 | 问题与证据 | 处理 |
| --- | --- | --- | --- | --- |
| F-01 | Major | `frontend/src/shared/ui/AttachmentUploader.tsx:178` | 成功态缺少服务端 SHA-256，未完全满足 AC-01 的“文件名、大小、哈希和可用状态”展示要求 | 成功 Alert 展示服务端 `sha256`，组件测试断言 64 位哈希 |
| F-02 | Medium | `backend/tests/api/test_spec04_minio_smoke.py:133`、`:190` | 原清理逻辑依赖测试结束时月份和 bucket 列表首页，跨月或对象较多时可能漏删 | 按服务端 `createdAt` 和附件 ID 计算精确对象键，删除后以同一 key 复核不存在 |
| F-03 | Medium | `frontend/src/app/pages/AuditEventsPage.tsx:120`、`:132` | 非法游标只保留旧数据时，页码和历史栈仍可能停留于失败游标 | 错误时回退最近成功页及历史栈，并保留错误提示；测试断言回到第 1 页 |
| F-04 | Medium | `frontend/src/app/pages/AuditEventsPage.tsx:49`、`:109` | CI 共享 runner 上回退页重新取数使 5 秒用例超时 | 已访问页 30 秒复用缓存，测试改用同步 `fireEvent`；文件连续 5 次通过 |
| F-05 | Low | `frontend/src/shared/api/client.ts:176` | `apiBlobRequest` 缺少二进制响应和 401 会话清理的直接测试 | 新增直接测试，覆盖 Blob、响应头、状态和 401 清理 |

## 5. 独立验证

- 后端 Ruff：63 个 source files，`All checks passed`。
- 严格 mypy：`src` 63 files，无问题。
- 后端全量：261 collected，`260 passed, 1 skipped`；跳过项为默认关闭的 MinIO 冒烟。
- MinIO 显式冒烟：`1 passed`；固定版本
  `RELEASE.2025-04-22T22-12-26Z`，二进制 SHA-256
  `bbdcbdd30118b478a6fe6f701264ea1139c11acd4aba5ddd7c4f1e5e8893b1ba`。
- bucket 清理：测试对象删除后列表为空，bucket 随后删除。
- 迁移：`20261213_0006 -> 20261213_0005 -> 20261213_0006`。
- 前端 lint、typecheck、build：通过；Vite 仅有既有大 chunk 提示。
- 前端全量：31 files / 182 tests 通过。
- 审计页面定向文件连续 5 次：每次 5 tests 通过。

## 6. 残余风险

- 真实验证使用本地测试 PostgreSQL 和本地 MinIO，不代表生产杀毒、KMS、对象存储网络已完成验证。
- 审计 CSV 为同步有界导出，大范围导出仍需后续异步任务 Spec。
- 审核页 30 秒内复用已访问页缓存；点击查询、重置或重新进入筛选会获取新数据。
- jsdom 下 Ant Design 仍产生既有 `getComputedStyle`、Drawer 弃用和 `act(...)` 告警，未影响结果。

## 7. 阶段结论

TL 审查结论为 `PASS`。当前提交仅因尚处 QA 前阶段而未满足 `delivery-gate`，该失败属于
预期未就绪。允许进入独立 QA、测试报告和 dry-run 发布准备。
