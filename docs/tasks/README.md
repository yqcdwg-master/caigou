# 任务契约目录

本目录保存每次交付的主契约，规定执行边界和验证方式。Codex 负责 PM 和 TL，可分别自行执行或委派 Dev、QA。实现、审查、测试和审批证据保存在 [`docs/delivery/<TASK-ID>/`](../delivery/README.md)。

## 文件命名

- 文件名格式：`<TASK-ID>-<slug>.md`，例如 `T02-09-iam-export.md`、`MGR-01-four-role-governance.md`。
- `TASK-ID` 使用大写字母、数字和连字符，格式为 `<前缀>-<两位以上序号>`，例如 `T02-09`、`MGR-01`。
- 一个 `TASK-ID` 唯一标识一次交付。每个 Spec 默认一份主契约，正文列出全部子任务、依赖和验证方式。`docs/tasks/<TASK-ID>-*.md` 必须恰好匹配一个文件。
- 本目录已有的 `T01-*`、`T02-*`、`ASSIGN-*` 是历史任务包；新任务必须使用 [`_TEMPLATE.md`](_TEMPLATE.md)。`MGR-01` 为治理启动任务，保留原始任务包格式。

## 模板与元数据

[`_TEMPLATE.md`](_TEMPLATE.md) 同时供人和机器使用。顶部 HTML 注释内是 TOML 元数据；提取注释内容后用 Python `tomllib` 解析。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `task_id` | string | 任务号，必须与文件名前缀和交付目录名一致。 |
| `spec` | string | 上游 Spec 目录名；治理任务可填任务号或 `N/A`。 |
| `role` | string | `pm`、`tl`、`dev`、`qa` 四选一。 |
| `phase` | string | `requirements`、`design`、`implementation`、`review`、`qa`、`release`、`governance` 之一。 |
| `base_branch` | string | 基线分支，通常为 `main`。 |
| `allowed_paths` | array[string] | 允许写入的路径；为空表示不得写文件。 |
| `forbidden_paths` | array[string] | 禁止写入的路径；优先于 `allowed_paths`。 |
| `depends_on` | array[string] | 依赖的 `TASK-ID`；依赖未验收时不得开始。 |
| `allowed_tools` | array[string] | bridge 分派时授予的工具白名单。 |
| `timeout_seconds` | integer | 单次执行超时，必须为正整数。 |
| `verification` | array[string] | 必须实际执行的验证命令。 |

可选字段：`title`、`revision`、`created_at`、`updated_at`、`manager`。

### 路径语义

- 以 `/` 结尾的值是目录前缀，覆盖该目录及其子目录，例如 `backend/src/caigou/api/`。
- 其他值是精确文件路径，例如 `docs/delivery/T02-09/implementation.md`。
- `forbidden_paths` 优先于 `allowed_paths`；冲突时视为禁止。
- 元数据是硬边界。经理分派前必须校验路径、角色、依赖和验证命令；正文不得放宽元数据。

## 正文必填章节

每个任务契约正文必须包含：

1. 背景
2. 目标
3. 必读
4. 交付物
5. 禁止事项
6. 验证
7. 报告格式

## 角色与产物边界

| 角色 | 允许写入 | 禁止写入 | 交付产物 |
| --- | --- | --- | --- |
| PM | `docs/delivery/<TASK-ID>/requirements.md` | 代码、设计、其他角色产物、`manifest.toml`、`approvals.toml` | `requirements.md` |
| TL | `docs/delivery/<TASK-ID>/design.md`、`code-review.md` | 产品代码、需求、其他角色产物、`manifest.toml`、`approvals.toml` | `design.md`、`code-review.md` |
| Dev | 已批准方案内的产品代码、单元测试、`docs/delivery/<TASK-ID>/implementation.md` | 需求、设计、其他角色产物、`manifest.toml`、`approvals.toml`、`main` | `implementation.md`、实现与单元测试 |
| QA | 测试代码与 fixtures、`docs/delivery/<TASK-ID>/test-report.md`、`release.md` | 生产代码、需求、设计、其他角色产物、`manifest.toml`、`approvals.toml`、上线决定 | `test-report.md`、`release.md` |

QA 可以新增或修改测试代码和 fixtures。需要改生产代码时退回 Dev，在同一交付内返工、复审和重测。

## 创建与分派流程

1. 经理确定 `TASK-ID`、上游 Spec、角色、阶段和依赖。
2. 复制 [`_TEMPLATE.md`](_TEMPLATE.md)，填写元数据和正文；`allowed_paths` 取最小集合。
3. 默认禁止 `.github/`、`tools/agent_bridge/`、`.agent-bridge/`、其他角色产物和 `manifest.toml`/`approvals.toml`；确需放开时由经理显式写明理由。
4. 用 `tomllib` 校验元数据语法，并检查角色枚举、路径语义、依赖是否存在。
5. 创建 `docs/delivery/<TASK-ID>/manifest.toml`（状态 `DRAFT`）和 `approvals.toml`（三个 gate 均为 `pending`）；这两个文件只能由经理维护。
6. 经理创建并维护唯一的交付分支和 Draft PR。子任务与各阶段复用同一 `TASK-ID`。按经理手册完成 PM、TL 和相应用户审批后开始 Dev，TL 审查通过后才可开始 QA。
7. 如通过 [bridge](../../tools/agent_bridge/README.md) 分派，按阶段和子任务限定 `role`、`phase`、路径、工具和验证命令。可把单次分派文件放在 `.agent-bridge/assignments/`，沿用主契约的 `task_id` 并遵守上表边界。分派文件不入库。实际 job ID 记入 `manifest.toml` 的 `bridge_job_ids`。
8. 经理独立检查 diff、运行 `verification` 并核对交付产物。主契约的 `verification` 必须覆盖全部子任务和集成回归。

## 契约变更

- 范围、角色、依赖、允许路径或验证命令发生变化时，提升 `revision` 并更新 `updated_at`，在任务包或交付目录记录原因。
- 不得静默修改已分派的契约。需要扩大范围时先停止任务，由经理评估后重新分派。
- 正常阶段交接无需改写主契约或新建 `TASK-ID`。不同阶段分别授权，不继承其他角色的权限。

## 与 Spec、交付的关系

- Spec 定义“做什么、为什么、验收标准”：[`docs/specs/`](../specs/)。
- 任务契约定义“谁在什么边界内做、如何验证”：本目录。
- 交付目录记录“实际做了什么、如何审查和测试、谁在何时批准”：[`docs/delivery/README.md`](../delivery/README.md)。
- 完整流程、审批规则和分支保护见 [`docs/development/MANAGER_PLAYBOOK.md`](../development/MANAGER_PLAYBOOK.md)。

## 禁止事项

- 禁止在任务契约中写入真实令牌、生产密钥、生产数据库连接或客户敏感数据。
- 禁止授予 `main` 直接推送、force push、merge 或删除分支的权限。
- 禁止员工创建或合并 PR。启用 bridge 分派后如遇故障，暂停相关分派并先修复。
