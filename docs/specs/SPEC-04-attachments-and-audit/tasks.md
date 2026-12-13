# SPEC-04 执行任务

## 交付方式

- `T04-01`～`T04-03` 已分别合入 `main`，保留原契约、交付目录和审批记录。
- `T04-04` 和 `T04-05` 归入一次交付 `SPEC-04-01`，共用一份主契约、`task/SPEC-04-01` 分支、一个 Draft PR 和 `docs/delivery/SPEC-04-01/`。需求、技术方案和上线按整次交付各申请一次。
- `T04-04` 基于已合入的后端接口完成前端和定向测试。`T04-05` 在同一分支验证完整流程，汇总回归和验收证据。两项均通过并获上线批准、满足合并门禁后，一次 squash merge 到 `main`。
- 每个子任务单独记录修改范围和验证结果，工作量限制按子任务计算，每项不超过 1.5 人日、20 个变更文件、12 条验收标准。
- 发现范围外问题，新增任务或新开 Spec，不直接夹带。
- 规格阶段所有任务为 `TODO`；实现开始后按实际完成情况更新状态，标记 `DONE` 必须附执行记录证据。

| ID | 任务 | 修改范围 | 验证方式 | 人日 | 状态 |
| --- | --- | --- | --- | --- | --- |
| T04-01 | 附件元数据、上传意图与对象存储适配 | `doc` schema 迁移、附件/扫描 ORM、对象存储适配器、上传意图与完成确认 API、文件校验、权限注册、配置与 compose 初始化 | 迁移升级/回退；上传意图、完成确认、哈希/类型/大小负例；权限负例；对象存储适配器测试；`ruff`、`mypy`、定向 pytest | 1.5 | VERIFYING |
| T04-02 | 附件绑定、下载授权与撤销 | `doc.attachment_link` 服务/仓储、业务主体授权接口、下载签名 URL、撤销和不可变规则、审计事件 | 绑定/重复绑定/不可变负例；跨组织下载 404；撤销后下载拒绝；AC-03/04/05；定向 pytest | 1.5 | VERIFYING |
| T04-03 | 审计查询与导出 API | 审计仓储、查询过滤与游标分页、有界 CSV 导出、`audit:read`/`audit:export` 权限、审计索引迁移 | 过滤/分页/排序；越权范围；导出留痕；CSV 不含正文；AC-06/07；定向 pytest | 1.0 | VERIFYING |
| T04-04 | 前端附件组件与审计查询页 | 类型化 API client、`AttachmentUploader`、`AttachmentList`、审计筛选/分页/导出页面、导航、权限门禁、组件测试 | `pnpm lint`、`pnpm typecheck`、`pnpm test`；上传状态机、错误提示、审计导出、403 展示 | 1.0 | DONE |
| T04-05 | 集成回归与验收证据 | README、Spec/tasks 证据、端到端 API 流程测试、MinIO compose 冒烟、迁移演练、AC 追踪 | 后端全量、前端全量、真实 PostgreSQL 迁移与对象存储冒烟、手工验收记录 | 1.0 | DONE |

## 拆分依据

- 命中触发条件：同时包含数据库迁移、后端 API、前端页面和多子系统回归；“附件”与“审计”是两个可独立验收的业务能力。
- 分为 5 个 `T04-xx` 子任务，以便逐项核对验收标准，并在最后一次集成回归中验证各模块的协作。

### SPEC-04-01 工作量核对

T04-04 涉及两项可独立验收的能力，T04-05 跨前端、后端和本地基础设施。
按经理手册 §3.1 在两项任务内分步验证，共用交付编号和审批。文件数为预估，含各步测试。

| 编号 | 范围 | 依赖 | 预计文件数 | 状态 | 验证与证据位置 |
| --- | --- | --- | --- | --- | --- |
| T04-04a | 附件上传、列表与下载 | T04-01、T04-02 | 8 | DONE | 上传状态、元数据、错误及下载权限组件测试，见 implementation.md |
| T04-04b | 审计导航、筛选、翻页与导出 | T04-03 | 9 | DONE | 页面交互、非法游标保留结果、拒绝与导出测试，见 implementation.md |
| T04-05a | 端到端 API 与权限、审计回归 | T04-01～03、T04-04 | 4 | DONE | AC-01～07 追踪与 AC-08 完整 API 流程，见 implementation.md |
| T04-05b | 真实环境演练与验收归档 | T04-05a | 6 | DONE | PostgreSQL、MinIO、前后端全量已通过，AC-01～AC-10 与发布清单见 test-report.md、release.md |

上述证据按阶段补齐，统一归档在 [SPEC-04-01](../../delivery/SPEC-04-01/)。

## 执行记录

| 日期 | 任务 | 结果 | 证据 | 备注 |
| --- | --- | --- | --- | --- |
| 2026-12-13 | 规格与开工 | 进行中 | 本 `spec.md`、`tasks.md`、`docs/tasks/T04-01-attachment-upload-core.md` | SPEC-03 已完成；先执行 PM 需求阶段 |
| 2026-12-13 | T04-01 附件上传核心 | 待发布审批 | `docs/delivery/T04-01/`、后端 237 passed、前端 156 tests | 需求/方案已确认；代码审查 PASS；QA PASS |
| 2026-12-13 | T04-02 附件绑定与下载授权 | 待发布审批 | `docs/delivery/T04-02/`、后端 248 passed、前端 156 tests | 需求/方案已确认；代码审查 PASS；QA PASS |
| 2026-12-13 | T04-03 审计查询与导出 | 待发布审批 | `docs/delivery/T04-03/`、后端 259 passed、前端 156 tests | 需求/方案已确认；代码审查 PASS；QA PASS |
| 2026-12-13 | T04-01～T04-03 合并记录 | 已合入 `main` | #9 `2b1608c`、#10 `2251b5a`、#11 `1187b87` | 后续交付仅包含 T04-04 和 T04-05 |
| 2026-12-13 | SPEC-04-01 立项 | 需求待确认 | [任务契约](../../tasks/SPEC-04-01-attachments-audit-ui-and-regression.md) | T04-04、T04-05 统一交付，尚未实施 |
| 2026-12-14 | T04-04 前端附件与审计 | 实现和 Dev 自测完成 | [implementation.md](../../delivery/SPEC-04-01/implementation.md) | 前端 31 files / 182 tests；上传前置元数据、成功哈希、失败重试和非法游标回退已覆盖 |
| 2026-12-14 | T04-05 集成与真实环境 | 实现证据完成，待独立 QA | [implementation.md](../../delivery/SPEC-04-01/implementation.md) | 后端全量 260 passed / 1 optional skipped；MinIO 显式冒烟 1 passed；迁移 `0006 -> 0005 -> 0006` |
| 2026-12-14 | T04-05 QA 验收 | PASS | [test-report.md](../../delivery/SPEC-04-01/test-report.md)、[release.md](../../delivery/SPEC-04-01/release.md) | AC-01～AC-10 覆盖，后端 260 passed / 1 optional skipped，MinIO 1 passed，前端 31 files / 182 tests，迁移往返和清理通过 |
