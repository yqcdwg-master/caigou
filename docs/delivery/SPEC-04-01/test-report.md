# SPEC-04-01 附件组件、审计页面与集成验收 测试报告

| 项目 | 内容 |
| --- | --- |
| 交付编号 | SPEC-04-01 |
| Revision | 1 |
| 阶段 | 测试与验收（qa） |
| 角色 | QA |
| 结论 | PASS |
| 日期 | 2026-12-14 |
| 被测代码提交 | `07a50a0e9d0bd09cab9bb470e700b2e88b0f228e` |
| 差异基线 | `1187b87924f1d3465539e32362c8273f31f5b645`（`main`） |
| 分支与 PR | `task/SPEC-04-01`，Draft PR #12 |
| 依据需求 | [`requirements.md`](requirements.md) Revision 1 |
| 依据设计 | [`design.md`](design.md) Revision 1 |
| 依据实现 | [`implementation.md`](implementation.md) Revision 1 |
| 依据代码审查 | [`code-review.md`](code-review.md) Revision 1，结论 `PASS` |

## 1. 测试结论

QA 在被测代码提交上独立执行了静态检查、定向 API 测试、后端全量回归、前端全量测试、
生产构建、真实 PostgreSQL 迁移往返和真实 MinIO 网络冒烟。AC-01～AC-10 均有自动化或
环境证据，未发现阻断缺陷。

本结论只表示测试通过，不表示线上批准，也不声称已执行生产部署或生产迁移。

## 2. 测试范围与环境

| 项目 | 实际值 |
| --- | --- |
| 操作系统 | macOS arm64 |
| Python | 3.12 |
| PostgreSQL | 16.13，本地专用 `caigou_test` 数据库 |
| Node.js | v24.11.0 |
| pnpm | 10.28.2 |
| MinIO | `RELEASE.2025-04-22T22-12-26Z` |
| MinIO 二进制 SHA-256 | `bbdcbdd30118b478a6fe6f701264ea1139c11acd4aba5ddd7c4f1e5e8893b1ba` |
| 对象存储范围 | `127.0.0.1:9000` 的临时隔离 bucket |

测试范围包括前端附件上传、列表、下载、审计筛选、游标分页、CSV 导出和权限门禁，
以及后端附件、绑定、撤销、审计查询、导出和真实 PostgreSQL、MinIO 集成链路。

不包含生产杀毒引擎、生产 KMS、生产对象存储网络、真实生产数据库和生产部署。

## 3. 精确差异范围

`git diff --stat main...07a50a0` 的结果为 27 个文件、3590 行新增、15 行删除。
产品变更位于 `frontend/src/`，另有后端验收测试、README、Spec/tasks 和交付材料。
本交付没有新增或修改 Alembic revision，也没有修改 `main` 上已有的后端生产实现。

## 4. 验收标准覆盖

| AC | 验收结果 | 主要证据 |
| --- | --- | --- |
| AC-01 上传成功链路 | 通过 | `AttachmentUploader.test.tsx` 断言哈希、上传意图、无业务令牌直传、完成确认及服务端文件名、大小、哈希和可用状态，`attachments.test.ts` 覆盖请求与二进制上传 |
| AC-02 失败与重试 | 通过 | `AttachmentUploader.test.tsx` 覆盖服务端拒绝、双击阻断、哈希失败不创建意图、直传失败不确认及网络恢复后重试，后端测试覆盖哈希、类型和大小负例 |
| AC-03 列表与下载权限 | 通过 | `AttachmentList.test.tsx` 覆盖元数据、`allowedActions` 下载门禁、授权后锚点下载和拒绝提示，后端覆盖跨用户与跨组织隐藏 |
| AC-04 审计入口与拒绝 | 通过 | `navigation.test.ts` 断言 `audit:read` 门禁，`AuditEventsPage.test.tsx` 断言 403 错误码、详情和追踪 ID，页面保持可用 |
| AC-05 组合筛选与结果 | 通过 | `AuditEventsPage.test.tsx` 断言组合参数、倒序结果、原因、前后值和追踪 ID，`test_audit_events.py::test_filter_and_order` 验证服务端过滤与排序 |
| AC-06 游标分页 | 通过 | 前端断言下一页、上一页、筛选保持和非法游标回退，后端 `test_cursor_pagination_stable`、`test_invalid_cursor` 验证游标语义 |
| AC-07 审计导出 | 通过 | 前端断言仅使用已应用筛选、无 `audit:export` 时隐藏、超限保留页面，后端 `test_export_csv_and_audit_trail` 断言 CSV、敏感内容排除和 `audit.exported` |
| AC-08 完整业务链路 | 通过 | `test_full_attachment_lifecycle_permissions_and_audit_export` 覆盖上传、完成、绑定、下载授权、撤销、撤销后拒绝、无动作 403、跨组织 404、审计查询和导出 |
| AC-09 全量质量门禁与迁移 | 通过 | Ruff、mypy、后端全量、前端四项门禁全部通过，PostgreSQL 完成 `0006 -> 0005 -> 0006` |
| AC-10 真实对象存储与归档 | 通过 | `test_real_minio_upload_read_download_and_revoke` 通过，bucket 对象数为 0 后删除，README、tasks、本报告和 `release.md` 使用同一组结果 |

## 5. 自动化与环境结果

| 检查 | 实际结果 |
| --- | --- |
| Ruff | PASS，`All checks passed!` |
| 严格 mypy | PASS，63 个 source files，无问题 |
| SPEC-04 后端定向 | PASS，23 tests |
| 后端全量 | PASS，`260 passed, 1 skipped, 1 warning in 43.49s` |
| 显式 MinIO 冒烟 | PASS，`1 passed, 1 warning in 0.64s` |
| 前端 lint | PASS，退出码 0 |
| 前端 typecheck | PASS，退出码 0 |
| 前端全量 | PASS，31 files / 182 tests，19.70s |
| 前端构建 | PASS，1628 modules，Vite 输出 `index-NMdFPbQ1.js` |
| 审计页稳定性 | PASS，连续 5 次，每次 5 tests |
| PostgreSQL 迁移 | PASS，`20261213_0006 -> 20261213_0005 -> 20261213_0006` |
| MinIO 清理 | PASS，测试后对象数为 0，bucket 删除成功，临时数据目录移除 |

默认后端全量中的唯一跳过项是显式启用的真实 MinIO 网络测试。该项随后在独立命令中实际
执行并通过，不属于未验证缺口。

## 6. 测试对象存储结果

MinIO 冒烟实际覆盖上传意图、预签名 PUT、服务端读取、完成确认、附件绑定、预签名 GET、
授权下载、撤销和撤销后拒绝。测试结束后按精确对象键复核列表为空，随后删除隔离 bucket。

报告没有记录签名 URL、访问密钥、临时对象键或文件正文。

## 7. 缺陷

| 编号 | 严重级别 | 状态 | 说明 |
| --- | --- | --- | --- |
| F-01～F-05 | Major/Medium/Low | 已关闭 | TL 审查发现的哈希展示、精确清理、游标回退、CI 稳定性与二进制 401 测试缺口均已修复，并由本次定向和全量测试复核 |
| BLOCKER-01 | Blocker | 无 | 未发现 |
| MAJOR-01 | Major | 无 | 未发现 |

## 8. CI 状态与审批边界

被测代码提交 `07a50a0` 是本地 QA 输入。QA 报告落盘后会形成新的 Draft PR head，只有该
最终 head 推送后生成的 `backend`、`frontend`、`agent-bridge` 三项代码检查全绿，且
`delivery-gate` 只出现预期未就绪失败，才可请求用户 `批准上线`。

本报告不以本地结果代替 GitHub checks，也没有运行只允许合并前使用的
`run-release-check`。

## 9. 未覆盖项与残余风险

1. 未执行真实浏览器连接真实后端的人工端到端流程。前端交互由 Vitest、Testing Library
   和 MSW 覆盖，后端由真实 PostgreSQL API 集成测试覆盖，两段由冻结 API 契约衔接。
2. 未验证生产杀毒引擎、生产 KMS、生产对象存储网络和生产凭据轮换。
3. 审计 CSV 为有界同步导出，大范围异步导出仍由后续 Spec 负责。
4. jsdom 下 Ant Design 仍输出既有 `getComputedStyle`、Drawer 弃用和 `act(...)` 警告，
   未导致测试失败。
5. 前端构建存在单 chunk 超过 500 kB 的既有提示，不阻塞本交付。

上述风险均已明确为非目标或已接受的运行风险。真实生产发布仍需用户下一次明确授权和独立
发布任务。

## 10. 阶段结论

QA 结论为 `PASS`。测试报告和 [`release.md`](release.md) 可以作为待审批产物提交，但
`release` gate 在用户明确回复 `批准上线` 前保持未批准状态。
