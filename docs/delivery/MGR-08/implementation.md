# MGR-08 实现摘要

## 修改文件

| 文件 | 子任务 | 变更摘要 |
| --- | --- | --- |
| `AGENTS.md` | MGR-08a/b | 按交付统一审批与合并；Dev/QA 可委派；子任务在 Spec `tasks.md` 追踪 |
| `docs/development/MANAGER_PLAYBOOK.md` | MGR-08a/b | v1.3：一交付一分支一 PR；子任务拆分阈值；TL 审查完整 diff、QA 覆盖集成回归 |
| `docs/delivery/README.md` | MGR-08a | 一次交付一个目录，子任务共用产物与审批 |
| `docs/tasks/README.md` | MGR-08a/b | 主契约说明；委派边界；员工不得创建/合并 PR |
| `docs/tasks/_TEMPLATE.md` | MGR-08a/b | 子任务目标表；收紧工具白名单与禁止事项 |
| `docs/03-采购系统MVP功能设计.md` | MGR-08c | `COMPETITIVE_QUOTATION` → `RFQ` |
| `docs/tasks/MGR-08-per-delivery-governance.md` | — | 交付主契约 |
| `docs/delivery/MGR-08/*` | — | 交付证据 |

## 未修改

- 代码、迁移、`backend/`、`frontend/`、`.github/`、`tools/agent_bridge/` 均未改动。
- 已合并交付的审批记录未回改。
- 采购方式实现与 OpenAPI 未改动（文档向代码对齐）。

## 验证

见 `test-report.md`：六条契约 `verification` 命令全部通过，四个 CI checks 全绿。

## 与方案偏差

无。
