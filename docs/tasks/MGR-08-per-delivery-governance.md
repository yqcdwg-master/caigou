# MGR-08：按交付编号统一治理修订

把“一子任务一分支一 PR”改为“一次交付一个 `TASK-ID`、一个分支、一个 Draft PR、一次 squash merge”，
同步 `AGENTS.md`、经理手册 v1.3、交付与任务目录说明，并修正采购方式枚举文档。

<!--
task_id = "MGR-08"
title = "按交付编号统一治理修订"
spec = "MGR"
role = "pm"
phase = "governance"
revision = 1
created_at = "2026-12-14"
updated_at = "2026-12-14"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "AGENTS.md",
  "docs/development/MANAGER_PLAYBOOK.md",
  "docs/delivery/README.md",
  "docs/tasks/README.md",
  "docs/tasks/_TEMPLATE.md",
  "docs/03-采购系统MVP功能设计.md",
  "docs/tasks/MGR-08-per-delivery-governance.md",
  "docs/delivery/MGR-08/",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "tools/agent_bridge/",
  ".agent-bridge/",
]
depends_on = ["MGR-07", "SPEC-04-01"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git log:*)",
  "Bash(shasum:*)",
]
timeout_seconds = 900
verification = [
  "test -s AGENTS.md",
  "rg -n '按 Spec 统一审批和合并' AGENTS.md",
  "rg -n '一次交付共用一个' docs/development/MANAGER_PLAYBOOK.md",
  "rg -n '一次交付一个目录' docs/delivery/README.md",
  "rg -n 'RFQ' docs/03-采购系统MVP功能设计.md",
  "test -s docs/delivery/MGR-08/manifest.toml",
]
-->

## 背景

SPEC-04-01 已按“一次交付、一个 PR、一次合并”的方式完成，但 `main` 上的治理文本仍是
MGR-07 的“单任务、单分支、单 PR”版本。制度与实际执行不一致，且 `docs/03` 仍使用
`COMPETITIVE_QUOTATION`，与 OpenAPI 的 `RFQ` 枚举不符。

## 目标

| 子任务编号 | 目标 | 依赖 | 修改范围 | 验证方式 |
| --- | --- | --- | --- | --- |
| MGR-08a | 治理文本统一为按交付编号审批、单分支单 PR 一次合并 | MGR-07 | `AGENTS.md`、`MANAGER_PLAYBOOK.md`、`docs/delivery/README.md`、`docs/tasks/README.md`、`_TEMPLATE.md` | `rg` 关键表述；文档间一致性人工核对 |
| MGR-08b | 明确 Dev/QA 可自行执行或限权委派，经理独立核验 | MGR-07 | 同上 | `rg` 委托边界表述 |
| MGR-08c | 采购方式枚举与 OpenAPI 对齐 | SPEC-04-01 | `docs/03-采购系统MVP功能设计.md` | `rg 'RFQ'` |

## 必读

- [`AGENTS.md`](../../AGENTS.md)
- [`docs/development/MANAGER_PLAYBOOK.md`](../development/MANAGER_PLAYBOOK.md)
- [`docs/delivery/README.md`](../delivery/README.md)
- [`docs/tasks/README.md`](README.md)
- [`docs/openapi/purchase-api.v1.yaml`](../openapi/purchase-api.v1.yaml)

## 交付物

- 修订后的治理文档与采购设计文档。
- `docs/delivery/MGR-08/` 全套交付证据。
- 一个 `task/MGR-08` 分支、一个 Draft PR、一次 squash merge。

## 禁止事项

- 不修改 `backend/`、`frontend/`、`.github/`、`tools/agent_bridge/`。
- 不放宽三个审批点、分支保护、四个必需 checks 和交付目录结构。
- 不推送 `main`，不强推，不合并 PR 以外的方式。
- 不夹带其他任务的未提交改动。

## 验证

```bash
test -s AGENTS.md
rg -n '按 Spec 统一审批和合并' AGENTS.md
rg -n '一次交付共用一个' docs/development/MANAGER_PLAYBOOK.md
rg -n '一次交付一个目录' docs/delivery/README.md
rg -n 'RFQ' docs/03-采购系统MVP功能设计.md
test -s docs/delivery/MGR-08/manifest.toml
```

## 报告格式

1. 交付编号、子任务编号与 `revision`。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 实际执行的验证命令与结果。
5. 与已批准方案的偏差及原因。
6. 未解决问题与风险。
