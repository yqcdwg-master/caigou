# 交付记录目录

`docs/delivery/` 保存每个任务的交付证据与审批记录。它是经理合并前的审计依据，不是部署系统，也不代表真实生产发布。

## 目录结构

```text
docs/delivery/
  README.md
  <TASK-ID>/
    manifest.toml
    requirements.md
    design.md
    implementation.md
    code-review.md
    test-report.md
    release.md
    approvals.toml
```

- 一次交付一个目录，目录名等于 `TASK-ID`。同一 Spec 的子任务共用一套产物和三个审批点，在实现、审查和测试报告中按子任务编号追踪结果。
- 文件缺失表示该阶段未完成；不得用空文件冒充完成。
- `manifest.toml`、`approvals.toml` 只能由经理维护。
- 阶段产物由 Codex 或受派的 Dev、QA 员工按各自权限写入，经经理核验后生效。

## 产物用途与责任人

| 文件 | 责任人 | 用途 | 进入下一阶段的条件 |
| --- | --- | --- | --- |
| `manifest.toml` | 经理 | 当前状态、分支、PR、commit、质量门禁和检查名 | 字段完整且与实际分支/PR 一致 |
| `requirements.md` | PM | 需求、用户故事、验收标准、范围、非目标、风险 | 用户明确 `确认需求` 并记录审批 |
| `design.md` | TL | 技术方案、接口/数据设计、权限、错误、测试策略、回滚 | 用户明确 `确认技术方案` 并记录审批 |
| `implementation.md` | Dev | 实现摘要、修改文件、验证结果、与方案偏差 | TL 代码审查通过 |
| `code-review.md` | TL | 审查结论、发现（含 `file:line`）、残余风险 | 结论为 `PASS` |
| `test-report.md` | QA | 测试用例、自动化/回归结果、缺陷、残余风险 | QA 完成并可进入发布准备 |
| `release.md` | QA | 发布清单、dry-run 步骤、回滚方案、监控项 | 用户明确 `批准上线` 并记录审批 |
| `approvals.toml` | 经理 | 追加式审批事件日志 | 三个 gate 的当前状态均为 `approved` |

## `manifest.toml`

`manifest.toml` 是任务当前状态的机器可读来源。示例：

```toml
schema_version = 1
task_id = "T02-09"
title = "IAM 用户导出"
spec = "SPEC-02-iam-and-data-scope"
status = "DRAFT"
branch = "task/T02-09"
base_branch = "main"
pr_number = 0
pr_url = ""
head_sha = ""
merged_commit = ""
release_mode = "dry-run"
created_at = "2026-12-12"
updated_at = "2026-12-12"
bridge_job_ids = []
required_checks = ["backend", "frontend", "agent-bridge", "delivery-gate"]

[artifacts]
requirements = "requirements.md"
design = "design.md"
implementation = "implementation.md"
code_review = "code-review.md"
test_report = "test-report.md"
release = "release.md"
approvals = "approvals.toml"

[quality_gates]
code_review = "pending"
tests = "pending"
delivery_gate = "pending"
```

> 示例中的哈希、commit 和 PR 编号均为占位值，不代表真实任务。

字段规则：

- `status`：见下方状态机，只能使用枚举值。
- `branch`：必须是 `task/<TASK-ID>`；不得指向 `main`。
- `base_branch`：固定为 `main`。
- `pr_number`：`0` 表示尚未创建 PR；创建后填写真实编号。
- `pr_url`：PR 链接；未创建时为空字符串。
- `head_sha`：`release` 审批记录时绑定的代码提交 `H1`，审批后不得直接改成后续
  commit。记录审批后，`publish-stage` 会提交 `approvals.toml`/`manifest.toml`，
  形成 PR head `H2`；门禁允许 `H1 -> H2` 且仅当 `H2` 紧邻 `H1` 并且只修改这两个
  元数据文件。任何代码、测试、报告、发布清单变化，或与 `H1` 不相邻的 head 都必须
  重新审批。
- `merged_commit`：squash merge 后在 `main` 上形成的唯一提交；未合并时为空字符串。
- `release_mode`：本轮固定为 `dry-run`，不得填写真实生产发布。
- `bridge_job_ids`：本任务所有 bridge job ID，按时间追加。
- `required_checks`：必须为 `backend`、`frontend`、`agent-bridge`、`delivery-gate`。
- `quality_gates`：`pending`、`passed`、`failed` 三选一。

## 状态机

| 状态 | 含义 | 进入条件 | 允许转出 |
| --- | --- | --- | --- |
| `DRAFT` | 任务契约和交付目录已创建 | 契约通过校验；三个 gate 为 `pending` | `REQUIREMENTS_APPROVED`、`BLOCKED`、`CANCELLED` |
| `REQUIREMENTS_APPROVED` | 需求已获用户确认 | `requirements` gate 为 `approved` 且哈希匹配 | `DESIGN_APPROVED`、`BLOCKED`、`CANCELLED` |
| `DESIGN_APPROVED` | 技术方案已获用户确认 | `design` gate 为 `approved` 且哈希匹配 | `IN_DEVELOPMENT`、`BLOCKED`、`CANCELLED` |
| `IN_DEVELOPMENT` | Dev 正在实现 | 已确认 Dev 工作范围，`task/<TASK-ID>` 分支存在 | `IN_REVIEW`、`BLOCKED`、`REWORK`、`CANCELLED` |
| `IN_REVIEW` | TL 正在审查代码 | Draft PR 存在；实现和自测完成；经理已独立验证 | `IN_QA`、`REWORK`、`BLOCKED`、`CANCELLED` |
| `IN_QA` | QA 正在测试和准备发布 | `code-review.md` 结论为 `PASS` | `RELEASE_APPROVED`、`REWORK`、`BLOCKED`、`CANCELLED` |
| `RELEASE_APPROVED` | 用户已批准上线 | `release` gate 为 `approved`；绑定 `head_sha`；测试/发布产物哈希匹配 | `MERGED`、`REWORK`、`BLOCKED`、`CANCELLED` |
| `MERGED` | 已 squash merge 到 `main` | 必需检查全部通过；`merged_commit` 已记录 | `CLOSED` |
| `CLOSED` | 任务完成并收尾 | dry-run 证据、清理记录和遗留风险已落盘 | 无 |
| `BLOCKED` | 被外部输入或故障阻塞 | 阻塞原因、责任人和恢复条件已记录 | 回到阻塞前状态或 `CANCELLED` |
| `REWORK` | 审查或测试要求返工 | 返工原因和返工契约 revision 已记录 | 回到 `IN_DEVELOPMENT` 或 `IN_REVIEW` |
| `CANCELLED` | 任务取消 | 取消原因和已产生产物已保留 | 无 |

状态只能前进或在 `BLOCKED`/`REWORK` 后回到明确状态；不得跳过审批 gate。每次状态变化更新 `updated_at`。

## `approvals.toml`

`approvals.toml` 是追加式事件日志。不得删除或重写历史事件；某个 gate 的当前状态等于该 gate 最后一条事件。

示例：

```toml
schema_version = 1
task_id = "T02-09"

[[event]]
gate = "requirements"
action = "approved"
at = "2026-12-12T10:00:00+08:00"
by = "user"
recorded_by = "manager"
statement = "确认需求"
artifacts = ["requirements.md"]
artifact_sha256 = ["0000000000000000000000000000000000000000000000000000000000000000"]
commit_sha = ""
reason = ""

[[event]]
gate = "design"
action = "approved"
at = "2026-12-12T14:00:00+08:00"
by = "user"
recorded_by = "manager"
statement = "确认技术方案"
artifacts = ["design.md"]
artifact_sha256 = ["0000000000000000000000000000000000000000000000000000000000000000"]
commit_sha = ""
reason = ""

[[event]]
gate = "release"
action = "approved"
at = "2026-12-12T18:00:00+08:00"
by = "user"
recorded_by = "manager"
statement = "批准上线"
artifacts = ["test-report.md", "release.md"]
artifact_sha256 = [
  "0000000000000000000000000000000000000000000000000000000000000000",
  "0000000000000000000000000000000000000000000000000000000000000000",
]
commit_sha = "0000000000000000000000000000000000000000"
reason = ""
```

字段规则：

- `gate`：只能是 `requirements`、`design`、`release`，分别对应用户审批点 `确认需求`、`确认技术方案`、`批准上线`。
- `action`：`approved`、`invalidated`、`rejected`。
- `at`：带时区的 ISO 8601 时间。
- `by`：审批人为 `user`；失效操作人为 `manager`；拒绝为 `user`。
- `recorded_by`：固定为 `manager`。
- `statement`：`approved` 时必须记录用户原话，不得改写；推荐用户直接回复 `确认需求`、`确认技术方案`、`批准上线`。
- `artifacts`：本 gate 绑定的产物文件，相对交付目录。
- `artifact_sha256`：与 `artifacts` 一一对应的 SHA-256；使用 `shasum -a 256 <file>`（macOS）或 `sha256sum <file>`（Linux）计算。
- `commit_sha`：`release` gate 必填，值为审批时绑定的代码提交 `H1`（即当时的 PR
  head）；其他 gate 可为空。审批后只允许一个仅修改交付元数据的提交 `H2` 作为 PR
  head，见下方“release 审批与元数据提交时序”。
- `reason`：`invalidated`/`rejected` 时必填；`approved` 时可为空。

记录规则：

- 只有用户在对话中明确确认对应审批点后，经理才能追加 `approved` 事件；沉默、推测、表情或“继续”不构成审批。
- 经理不得代替用户填写审批，也不得把员工完成报告当作审批。
- 产物或 commit 变化时，经理追加 `invalidated` 事件，写明原因和受影响产物，然后要求重新确认。
- `release` gate 的 `commit_sha` 必须等于 `manifest.toml` 的 `head_sha`；不一致时不得合并。

### release 审批与元数据提交时序

1. 用户说出 `批准上线` 时，经理在代码提交 `H1` 上记录 `release` 事件，事件
   `commit_sha = H1`，同时把 `manifest.head_sha` 写为 `H1`。
2. 记录审批会修改 `approvals.toml` 和 `manifest.toml`；`publish-stage` 随后提交
   这两个文件，形成 `H2`，这是审批后**唯一允许**的提交。
3. 交付门禁接受 PR head `H2`，条件是 `H2` 紧邻 `H1`（`H2^ == H1`）且 `H1..H2`
   只修改 `approvals.toml`、`manifest.toml`。此判断统一由
   `delivery_docs.release_binding_valid` 完成，门禁与合并共用同一实现。
4. 任何代码、测试、报告、发布清单变化，或 `H1` 与 head 不相邻、`H2` 还夹带其他
   文件，都会使 `release` 审批失效，必须重新测试和 `批准上线`；不得放宽为任意提交。
5. `HEAD == H1`（尚未提交元数据）同样有效，便于本地审批后立即校验。

## 审批失效规则

| 变更 | 失效的审批/质量门禁 | 必须重做 |
| --- | --- | --- |
| `requirements.md` 变化 | `requirements`、`design`、`release` | PM 重新产出需求；用户重新 `确认需求`；TL 重新设计并重新确认；Dev/QA 按新需求返工 |
| `design.md` 变化 | `design`、`release` | TL 重新设计；用户重新 `确认技术方案`；Dev 按新方案实现；TL 重审；QA 重测 |
| 代码或 commit 变化（代码审查后） | 代码审查结论、`release` 审批 | TL 重新审查；QA 重新测试；用户重新 `批准上线` |
| `code-review.md` 变化 | `release` 审批 | QA 基于新审查重测；用户重新 `批准上线` |
| `test-report.md` 或 `release.md` 变化 | `release` | QA 更新证据；用户重新 `批准上线` |
| 分支被 force push 或 rebase 重写 | 全部审批与审查 | 禁止；按流程事故处理，重新走审查、测试和审批 |
| 已合并到 `main` 后需要变更 | 不适用 | 新建 `TASK-ID`，不得修改已合并任务的审批历史 |

不得通过编辑审批文件“修复”状态；只能追加新事件。

## PR 引用方式

- 经理为整次交付创建一个 `task/<TASK-ID>` 分支和一个 Draft PR，目标分支为 `main`。PR 正文列出全部子任务，完成后统一合并一次。
- PR 标题使用带 scope 的 Conventional Commits，并包含 `TASK-ID`，例如 `feat(iam): add user export (T02-09)`。
- PR 正文必须包含：
  - `Task: docs/tasks/<TASK-ID>-<slug>.md`
  - `Spec: docs/specs/<SPEC>/spec.md`
  - `Delivery: docs/delivery/<TASK-ID>/`
  - `Approvals: docs/delivery/<TASK-ID>/approvals.toml`
  - 实际执行的验证命令与结果
  - 风险、回滚方式和未解决问题
- PR 编号和 URL 写入 `manifest.toml` 的 `pr_number`、`pr_url`。
- 只有 `release` gate 为 `approved`、必需检查全部通过、且 `release_binding_valid`
  接受审批 `commit_sha`（`H1`）与 PR `head_sha`（`H1` 或紧邻的元数据提交 `H2`）时，
  经理才能把 Draft PR 标记为可合并并执行 squash merge。
- 合并后 `main` 上只形成一个任务提交；`merged_commit` 写入 manifest，任务分支由经理清理。

## 不得虚构真实部署

- 本轮 `release.md` 只能描述发布 dry-run：构建、测试、迁移演练、回滚演练和检查清单。
- 不得声称已部署生产、已执行生产迁移、已切换 DNS/证书或已通知客户。
- 真实生产发布需要新的、明确的用户授权和独立发布任务；不得修改历史交付记录来补写未发生的部署。
- `manifest.toml` 的 `release_mode` 始终为 `dry-run`，直到后续制度明确允许其他模式。

## 相关入口

- 经理手册：[`docs/development/MANAGER_PLAYBOOK.md`](../development/MANAGER_PLAYBOOK.md)
- 任务契约：[`docs/tasks/README.md`](../tasks/README.md)、[`docs/tasks/_TEMPLATE.md`](../tasks/_TEMPLATE.md)
- 任务桥：[`tools/agent_bridge/README.md`](../../tools/agent_bridge/README.md)
