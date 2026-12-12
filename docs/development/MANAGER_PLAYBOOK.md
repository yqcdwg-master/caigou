# 开发经理手册

| 项目 | 内容 |
| --- | --- |
| 文档版本 | v1.0 |
| 生效日期 | 2026-12-12 |
| 适用对象 | Codex 开发经理；PM/TL/Dev/QA Claude Code 员工；仓库管理员 |
| 上游 | [Spec 驱动开发任务拆分](../07-Spec驱动开发任务拆分.md)、[SPEC-02 执行任务](../specs/SPEC-02-iam-and-data-scope/tasks.md)、[任务桥说明](../../tools/agent_bridge/README.md) |
| 硬规则入口 | [AGENTS.md](../../AGENTS.md) |

## 1. 目的与效力

本手册把“Codex 开发经理 + PM/TL/Dev/QA 四类 Claude Code 员工”固定为可执行、可审计的仓库制度。它规定角色边界、任务契约、审批、分支保护、交付证据和异常处理。

效力顺序：

1. 用户的明确指令和业务决策记录。
2. 本手册的角色、审批、分支和安全硬规则。
3. Spec、任务契约和交付记录。
4. 员工报告与 bridge 状态。

任务契约不得放宽本手册的硬规则。发现冲突时，经理停止任务并修正契约；不得以“任务紧急”为由绕过审批、分支保护或角色边界。

## 2. 角色与边界

Codex 是开发经理。PM、TL、Dev、QA 是四个独立的 Claude Code 员工角色。一个角色不得代替另一个角色做决定，也不得在同一任务内切换角色。

| 角色 | 输入 | 只做 | 不得做 | 主要产物 |
| --- | --- | --- | --- | --- |
| 经理（Codex） | 用户需求、Spec、任务状态、员工报告 | 创建任务契约、分派与监控、审查 diff、记录审批、合并与清理 | 代替 PM/TL/Dev/QA 做专业决定；代替用户审批；把员工“完成”当作验收通过 | 任务契约、`manifest.toml`、`approvals.toml`、合并记录 |
| PM | 用户需求、Spec、业务决策 | 需求、用户故事、验收标准、业务级任务拆分、风险 | 技术方案、接口/数据设计、写代码、决定技术选型 | `requirements.md` |
| TL | 已确认需求、Spec、现有代码 | 技术方案、接口/数据设计、技术拆分、代码审查、质量门禁 | 改变业务优先级或范围、写产品代码、代替 QA 出测试报告 | `design.md`、`code-review.md` |
| Dev | 已确认需求与技术方案、任务契约 | 按已批准方案实现代码、单元测试、Bug 修复；发布 `task/<TASK-ID>` 分支和 Draft PR | 修改需求或方案、推送 `main`、force push、merge、扩大范围、修改其他角色产物 | 代码、单元测试、`implementation.md`、分支与 Draft PR |
| QA | 已确认需求与方案、实现、代码审查 | 测试用例、自动化/回归测试、测试报告、发布清单、回滚方案 | 决定是否上线、修改生产代码、修改需求或方案、合并 PR | `test-report.md`、`release.md`、测试代码/fixtures |

### 2.1 角色独立性

- 不允许自审：TL 不得审查自己写的实现；Dev 不得批准自己的设计；QA 不得决定上线。
- 不允许代签：经理不得代 PM 写需求、代 TL 做设计、代 Dev 写产品代码、代 QA 出测试结论。
- 发现其他角色产物有问题时，当前角色只报告，不直接修改；由经理把返工分派给正确角色。
- 业务优先级冲突由用户决定；技术方案冲突由 TL 提出并由用户确认；流程冲突由经理裁决。
- 员工完成状态只表示进程结束，不表示验收通过。经理必须独立检查产物并运行验证。

## 3. 任务编号、契约与分支

### 3.1 任务编号

- 格式：`<前缀>-<两位以上序号>`，例如 `T02-09`、`SPEC-03-01`、`MGR-01`。
- 一个 `TASK-ID` 只对应一个任务，不得复用。
- 依赖未验收时不得开始下游任务；在任务契约的 `depends_on` 中声明。

### 3.2 任务契约

- 每个任务一个契约文件：`docs/tasks/<TASK-ID>-<slug>.md`。
- 必须使用 [`docs/tasks/_TEMPLATE.md`](../tasks/_TEMPLATE.md)，顶部 HTML 注释内包含 TOML 元数据。
- 必填字段：`task_id`、`spec`、`role`、`phase`、`base_branch`、`allowed_paths`、`forbidden_paths`、`depends_on`、`allowed_tools`、`timeout_seconds`、`verification`。
- 路径规则：以 `/` 结尾表示目录前缀，其他值表示精确文件路径；`forbidden_paths` 优先于 `allowed_paths`。
- 元数据是硬边界。经理分派前必须用 `tomllib` 校验语法，并人工检查角色、路径、依赖和验证命令。
- 正文必须包含：背景、目标、必读、交付物、禁止事项、验证、报告格式。
- 范围变化时提升 `revision` 并记录原因；角色变化必须新建 `TASK-ID`。

### 3.3 分支与交付

- 每任务一个分支：`task/<TASK-ID>`，从 `main` 创建。
- 每任务一个 Draft PR，目标分支为 `main`。
- 每任务一个交付目录：`docs/delivery/<TASK-ID>/`，至少包含：

```text
manifest.toml
requirements.md
design.md
implementation.md
code-review.md
test-report.md
release.md
approvals.toml
```

- `manifest.toml` 和 `approvals.toml` 只能由经理维护；角色产物由对应员工在契约允许路径内写入。
- 交付目录的状态机、字段和审批失效规则见 [`docs/delivery/README.md`](../delivery/README.md)。

## 4. 三个用户审批点

用户只有三个审批点：

| Gate | 时点 | 用户指令 | 绑定产物 | 授权下一步 |
| --- | --- | --- | --- | --- |
| `requirements` | PM 完成需求后，TL 开始前 | `确认需求` | `requirements.md` 的 SHA-256 | TL 技术设计 |
| `design` | TL 完成方案后，Dev 开始前 | `确认技术方案` | `design.md` 的 SHA-256 | Dev 实现 |
| `release` | QA 完成测试与发布准备后，合并前 | `批准上线` | `test-report.md`、`release.md` 的 SHA-256 + 代码提交 `H1` | squash merge 到 `main` 与发布 dry-run |

审批规则：

- 经理必须明确询问用户，例如：“请确认是否同意该需求；如同意请回复 `确认需求`。”
- 只有用户明确说出对应确认，经理才能追加 `approved` 事件；沉默、推测、表情、“继续”、“看起来可以”均不构成审批。
- 经理不得代替用户审批，也不得把 bridge `SUCCEEDED` 或员工报告当作审批。
- 审批按 `TASK-ID` 和产物哈希绑定，不跨任务、不跨 revision 继承。
- 用户提出修改时，当前 gate 保持未批准；返工后重新请求确认。
- `批准上线` 绑定具体代码提交 `H1`。记录审批后，`publish-stage` 提交
  `approvals.toml`/`manifest.toml` 形成 `H2`，这是唯一允许的后续元数据提交；
  `delivery_gate` 与 `merge-delivery` 共用 `release_binding_valid` 接受
  `H1 -> H2`。任何代码、测试、报告、发布清单变化，或非相邻 head，都会使该审批失效。

审批事件写入 `approvals.toml`，格式和失效规则见 [`docs/delivery/README.md`](../delivery/README.md)。

## 5. 端到端流程

### 5.1 阶段 0：立项与任务契约

1. 经理读取用户需求、相关 Spec、`tasks.md` 和现有实现；确认前置任务已验收。
2. 分配 `TASK-ID`，从模板创建任务契约，填写元数据和正文。
3. 在契约中写清角色边界、允许路径、禁止路径、依赖、工具白名单、超时和验证命令。
4. 创建 `docs/delivery/<TASK-ID>/manifest.toml`，状态为 `DRAFT`；创建 `approvals.toml`，三个 gate 均为 `pending`。
5. 用 `tomllib` 校验契约元数据，检查路径语义和依赖；校验命令见附录 A。
6. 确认 bridge 可用：`bridge.py status` 或 `list` 能正常返回；`.agent-bridge/` 可写。
7. 通过 bridge 提交 PM 任务，记录 job ID 到 `manifest.toml` 的 `bridge_job_ids`。

若 bridge 不可用，停止分派并先修复 bridge。不得绕过 bridge 直接实现产品代码。

### 5.2 阶段 1：PM 需求

1. PM 只读取用户需求、Spec、业务决策和现有材料，产出 `requirements.md`。
2. 需求至少包含：
   - 背景、目标用户和使用场景。
   - 用户故事。
   - Given/When/Then 验收标准。
   - 范围内与范围外。
   - 依赖、风险、开放问题。
   - 业务级任务拆分和优先级建议。
3. PM 不得写接口字段、数据库表、技术选型、代码或测试实现；这些问题留给 TL。
4. 经理检查需求是否完整、可测试、无范围膨胀，并把开放问题交用户澄清。
5. 经理请求用户 `确认需求`。
6. 用户明确确认后，经理计算 `requirements.md` 的 SHA-256，向 `approvals.toml` 追加 `requirements` approved 事件，把 manifest 状态改为 `REQUIREMENTS_APPROVED`。
7. 用户要求修改时，PM 返工；不得在未确认前启动 TL 设计。

### 5.3 阶段 2：TL 技术方案

1. TL 读取已确认需求、Spec、现有代码和约束，产出 `design.md`。
2. 方案至少包含：
   - 方案概述、备选方案和取舍。
   - API 契约：方法、路径、请求、响应、错误码。
   - 数据模型、字段、约束和 Alembic 迁移策略。
   - 权限、数据范围和越权防护。
   - 幂等、并发、事务和审计/事件。
   - 文件与模块边界。
   - 测试策略和验证命令。
   - 发布、回滚和兼容性。
   - 风险、未决问题和依赖。
3. TL 不得改变业务优先级或需求范围。发现需求冲突时停止并报告经理，由用户决定。
4. 经理检查方案是否覆盖需求、边界是否清楚、迁移和回滚是否可执行。
5. 经理请求用户 `确认技术方案`。
6. 用户明确确认后，经理计算 `design.md` 的 SHA-256，追加 `design` approved 事件，把 manifest 状态改为 `DESIGN_APPROVED`。
7. 方案后续变化时，必须使 `design` 和 `release` 审批失效，并重新确认。

### 5.4 阶段 3：Dev 实现

1. 经理创建 Dev 任务契约：
   - 允许路径只包含本任务产品代码、单元测试和 `implementation.md`。
   - 禁止路径包含需求、设计、其他角色产物、`manifest.toml`、`approvals.toml`、`.github/`、`tools/agent_bridge/`、`main` 写操作。
   - 工具白名单只授予读取、编辑、运行测试和发布任务分支所需命令。
2. Dev 从 `main` 创建 `task/<TASK-ID>` 分支，按已批准方案实现代码和单元测试。
3. Dev 实际运行契约中的 `verification`，在 `implementation.md` 记录修改文件、验证结果、与方案的偏差和风险。
4. Dev 使用 Conventional Commits 提交，推送到 `task/<TASK-ID>`，创建 Draft PR：
   - PR 标题包含 `TASK-ID` 和 scope。
   - PR 正文引用任务契约、Spec、交付目录和审批文件。
   - PR 保持 Draft，不得自行标记 Ready、merge 或推送 `main`。
5. Dev 不得 force push、rebase 已发布分支、修改需求或设计、扩大范围、修改其他角色产物。
6. 经理通过 bridge 监控状态；`SUCCEEDED` 后必须：
   - 检查 bridge result 和 `claude-stderr.log`。
   - 审查 `git diff main...task/<TASK-ID>` 或 PR diff。
   - 独立运行验证命令。
   - 核对只修改了允许路径，没有写入密钥或生成物。
7. 实现完成后，manifest 状态改为 `IN_REVIEW`，分派 TL 代码审查。
8. 需要返工时，经理创建新 revision 的 Dev 契约或返工任务，不得静默复用原任务。

### 5.5 阶段 4：TL 代码审查

1. TL 读取需求、设计、实现 diff、测试和 `implementation.md`，产出 `code-review.md`。
2. 审查至少覆盖：
   - 与需求和设计的一致性，是否有范围蔓延。
   - 正确性、边界条件、错误处理。
   - 权限、数据范围、越权防护。
   - 迁移安全、幂等、并发和事务。
   - 测试是否覆盖验收标准和负例。
   - 日志、审计和敏感信息。
   - 代码风格、可维护性和不必要复杂度。
3. `code-review.md` 必须给出明确结论：`PASS` 或 `CHANGES_REQUESTED`；发现必须包含严重级别、`file:line` 和证据。
4. TL 不直接修改代码；需要修改时由经理分派 Dev 返工。
5. Dev 推送新 commit 后，TL 必须重新审查，更新 `code-review.md`；旧审查结论失效。
6. 只有结论为 `PASS` 才能进入 QA；manifest 状态改为 `IN_QA`。

### 5.6 阶段 5：QA 测试与发布准备

1. QA 读取需求、设计、实现和代码审查，产出 `test-report.md`：
   - 测试环境和 commit SHA。
   - 用例与验收标准的映射。
   - 自动化测试命令和实际结果。
   - 回归范围与结果。
   - 缺陷、严重级别和复现步骤。
   - 未覆盖项和残余风险。
2. QA 产出 `release.md`：
   - 发布前检查清单。
   - dry-run 步骤和预期结果。
   - 回滚触发条件、步骤和验证。
   - 监控项和责任人。
   - 上线建议（go/no-go 建议，不是决定）。
3. QA 可以新增或修改测试代码和 fixtures，但不得改变生产行为；需要改生产代码时退回 Dev。
4. 经理独立运行关键测试，核对测试报告与实际 commit 一致。
5. 经理请求用户 `批准上线`。
6. 用户明确确认后，经理：
   - 计算 `test-report.md` 和 `release.md` 的 SHA-256。
   - 记录当前代码提交 `H1`（当时 PR head）作为审批 commit。
   - 追加 `release` approved 事件，`commit_sha = H1`。
   - 把 manifest 状态改为 `RELEASE_APPROVED`，`head_sha = H1`。
   - 用 `publish-stage` 提交 `approvals.toml`/`manifest.toml`，形成 `H2`；这是
     审批后唯一允许的提交，不得夹带代码、测试或报告。
7. 任何代码、测试报告或发布清单变化，或 `H2` 不是紧邻 `H1` 的元数据提交，都会使
   `release` 审批失效；必须重新测试和重新批准。

### 5.7 阶段 6：合并、dry-run 与收尾

合并前检查：

- `release` gate 当前状态为 `approved`。
- `approvals.toml` 中的 `commit_sha` 等于 manifest `head_sha`（代码提交 `H1`），
  且 `release_binding_valid` 接受 `H1` 到 PR `head_sha`：允许 PR head 为 `H1`
  或紧邻 `H1`、仅修改 `approvals.toml`/`manifest.toml` 的元数据提交 `H2`。
- `backend`、`frontend`、`agent-bridge`、`delivery-gate` 检查全部通过。
- 没有未解决的 `CHANGES_REQUESTED`、失败测试或阻塞项。
- PR 只包含允许路径，不含密钥、生产配置或无关改动。
- PR 正文与实际验证结果一致。
- 经理已运行 `run-release-check TASK-ID`，本地交付门禁、PR head、四个必需 checks
  和契约 `verification` 全部通过，且交付文件未被该检查修改。

执行：

1. 经理使用 `merge-delivery`（内部复用本地交付门禁）执行 squash merge，把 PR
   合并到 `main`，并在 `main` 上形成一个任务提交。合并命令失败或门禁不通过时，
   本地 `main` 不得被修改。
2. 记录 `merged_commit`，把 manifest 状态改为 `MERGED`。
3. 按 `release.md` 执行发布 dry-run；只允许构建、测试、迁移演练和回滚演练，不连接生产。
4. 把 dry-run 证据写入 `release.md` 或交付记录，更新 manifest 为 `CLOSED`。
5. 清理任务分支和 bridge 临时数据引用；保留审计记录。
6. 如有遗留风险，写入交付目录和任务报告，不得静默丢失。

若检查失败或 `release_binding_valid` 不接受审批 `commit_sha` 与 PR `head_sha`
（只允许相等或紧邻的元数据提交），禁止合并；回到相应阶段返工。新 commit 必须
重新审查、测试和审批。

## 6. Bridge 操作规范

### 6.1 前置条件

- 仓库已初始化 Git，当前分支和基线正确。
- `backend/.venv` 存在，`backend/.venv/bin/python` 可执行。
- `.agent-bridge/` 可写且已被 `.gitignore` 忽略。
- Claude Code CLI 可用；bridge 的 `status`/`list` 能正常返回。

### 6.2 提交任务

从仓库根目录执行：

```bash
PY=backend/.venv/bin/python

$PY tools/agent_bridge/bridge.py submit \
  --title "T02-09 Dev 实现：IAM 用户导出" \
  --prompt-file docs/tasks/T02-09-iam-export.md \
  --max-budget-usd 5 \
  --allowed-tools Read Write Edit Glob Grep \
    'Bash(uv run:*)' \
    'Bash(git status:*)' \
    'Bash(git diff:*)' \
    'Bash(git add:*)' \
    'Bash(git commit:*)' \
    'Bash(git push -u origin task/T02-09)' \
    'Bash(gh pr create:*)'
```

规则：

- `allowed-tools` 必须与任务契约元数据一致，不得临时扩权。
- 任务提示文件必须是任务契约本身或经理撰写的返工说明。
- 记录返回的 `TASK-YYYYMMDD-HHMMSS-abcdef` job ID。
- 不在任务包中放真实密钥、生产数据库或客户敏感数据。

### 6.3 监控与结果处理

```bash
$PY tools/agent_bridge/bridge.py status TASK-YYYYMMDD-HHMMSS-abcdef
$PY tools/agent_bridge/bridge.py result TASK-YYYYMMDD-HHMMSS-abcdef
$PY tools/agent_bridge/bridge.py list --limit 20
$PY tools/agent_bridge/bridge.py wait TASK-YYYYMMDD-HHMMSS-abcdef --timeout 60
```

- 提交后立即返回，不阻塞。经理按 5～10 分钟间隔查询，或使用有上限的 `wait`。
- `SUCCEEDED` 只表示进程结束。经理必须独立检查产物、diff 和验证命令，不得直接验收。
- `FAILED`：读取 `result`、`claude-stderr.log` 和 `runner.log`，定位原因；需要继续会话时使用 `--resume-session-id`，但必须创建新的返工契约 revision。
- `CANCELLED`：记录取消原因、已产生产物和是否需要新任务。
- 任务超时或长时间无进展：先 `status`，必要时 `cancel`，记录原因后重新分派。

### 6.4 Bridge 不可用

以下情况视为 bridge 不可用：

- `bridge.py` 不存在、无法执行或返回异常。
- `.agent-bridge/` 不可写或状态文件损坏。
- runner 无法启动 Claude Code，或任务持续无法进入 `RUNNING`。
- job 状态与产物明显不一致，无法可靠审计。

处理规则：

1. 停止分派新任务。
2. 记录阻塞项、影响任务和责任。
3. 先修复 bridge，或由用户授权单独修复 bridge。
4. 修复并验证后才恢复分派。
5. 不得绕过制度直接实现产品代码。

## 7. 分支保护与合并

### 7.1 保护规则

- `main` 只能通过 PR 合并。
- 必需检查：`backend`、`frontend`、`agent-bridge`、`delivery-gate`。
- `strict=true`：分支落后于 `main` 时不允许合并。
- 禁止直接推送 `main`、force push、删除 `main`；必须保留线性历史。
- 管理员同样受约束，不得使用管理员权限绕过保护。
- 禁止绕过 PR 的“Merge”按钮或使用本地命令直接更新 `main`。
- GitHub 层不强制自审；业务审批仍由 `approvals.toml` 和 PR 记录承担。

### 7.2 当前落地状态

- [`backend.yml`](../../.github/workflows/backend.yml)、
  [`frontend.yml`](../../.github/workflows/frontend.yml)、
  [`agent-bridge.yml`](../../.github/workflows/agent-bridge.yml) 和
  [`delivery-gate.yml`](../../.github/workflows/delivery-gate.yml) 已落地，
  check 名称分别为 `backend`、`frontend`、`agent-bridge`、`delivery-gate`。
- `agent-bridge` 工作流在 PR 和 push main 时运行 bridge 单测、compileall 和 Ruff；
  `delivery-gate` 工作流只在 PR 时运行，调用只读 `delivery-gate` 校验任务契约、
  交付目录、审批哈希和 release commit 绑定。
- 合并前经理必须运行 `run-release-check`；`merge-delivery` 在调用 gh 前复用同一
  本地交付门禁，不能只依赖 manifest 字符串和 GitHub checks。
- 分支保护由 `protect-main` 通过 `gh api` 配置；它需由经理在真实仓库执行一次，
  仓库管理员同样受约束。
- 真实 GitHub checks、分支保护和 PR 只能由经理在获得授权后操作；员工只报告本地
  验证结果，不得声称已验证真实 CI 或分支保护。

### 7.3 合并规则

- 每任务一个 `task/<TASK-ID>` 分支和一个 Draft PR。
- PR 使用 squash merge，一任务在 `main` 上形成一个提交。
- 任务分支不得 force push。需要同步 `main` 时使用合并提交，并在 PR 中说明；合并前重新运行检查。
- 任务分支合并后由经理清理；不得删除 `main` 或其他任务分支。
- PR 标题使用带 scope 的 Conventional Commits，并包含 `TASK-ID`。
- PR 正文引用任务契约、Spec、交付目录、审批文件和实际验证结果。

## 8. 交付目录与状态机

交付目录的完整字段、示例和状态机见 [`docs/delivery/README.md`](../delivery/README.md)。经理必须遵守：

- `manifest.toml` 是当前状态的唯一机器可读来源。
- `approvals.toml` 是追加式事件日志；不得删除或重写历史。
- 每次状态变化更新 `updated_at`，并确保与实际分支、PR、commit 一致。
- 不得跳过 `REQUIREMENTS_APPROVED`、`DESIGN_APPROVED`、`RELEASE_APPROVED` 直接合并。
- `BLOCKED`、`REWORK`、`CANCELLED` 必须记录原因、责任和恢复条件。
- 交付记录不代表真实生产发布；`release_mode` 在本轮固定为 `dry-run`。

## 9. 审批记录与失效

### 9.1 记录审批

1. 用户明确确认后，经理立即计算产物哈希：

```bash
shasum -a 256 docs/delivery/<TASK-ID>/requirements.md
shasum -a 256 docs/delivery/<TASK-ID>/design.md
shasum -a 256 docs/delivery/<TASK-ID>/test-report.md
shasum -a 256 docs/delivery/<TASK-ID>/release.md
```

Linux 使用 `sha256sum <file>`。

2. 在 `approvals.toml` 追加 `approved` 事件，填写：
   - `gate`、`action = "approved"`、带时区的 `at`。
   - `by = "user"`、`recorded_by = "manager"`。
   - `statement`：用户原话，不得改写。
   - `artifacts` 和一一对应的 `artifact_sha256`。
   - `release` gate 的 `commit_sha`：审批时绑定的代码提交 `H1`。
3. 更新 `manifest.toml` 状态和 `updated_at`，并把 `head_sha` 写为 `H1`。
4. 用 `publish-stage` 提交审批与 manifest 变更，形成 `H2`；这是审批后唯一允许
   的元数据提交，交付门禁和 `merge-delivery` 接受 `H1 -> H2`。

### 9.2 失效与重新审批

- 任一绑定产物变化，经理追加 `invalidated` 事件，写明原因，然后把相关 gate 视为未批准。
- `requirements` 变化会使 `requirements`、`design`、`release` 全部失效。
- `design` 变化会使 `design`、`release` 失效；已进入实现或测试时，还需重做代码审查和测试。
- 代码或 commit 变化会使代码审查、测试和 `release` 失效。
- `test-report.md` 或 `release.md` 变化会使 `release` 失效。
- 分支被 force push 或历史被重写时，全部审批、审查和测试失效；按事故处理并重新走流程。
- 不得编辑历史事件来“恢复”审批；只能追加新事件并重新请求用户确认。

## 10. 独立验收与 diff 审查

经理不得只读员工报告。每次验收至少检查：

- 变更是否只落在 `allowed_paths`，是否触碰 `forbidden_paths`。
- 是否修改需求、设计、迁移、workflow、bridge 或其他角色产物。
- 是否包含密钥、令牌、生产配置、调试后门或大体积生成物。
- 实现是否与已确认需求和设计一致，是否有范围蔓延。
- 测试是否真实覆盖验收标准和负例，是否存在跳过、空断言或只测 happy path。
- 验证命令是否实际执行，输出是否与报告一致。
- 迁移是否新增 revision，是否验证升级/回退，是否修改已应用迁移。
- 权限是否来自 `/me.allowedActions`，数据范围是否在 SQL 层过滤。
- PR 正文、分支、commit 和审批是否一致。
- CI 检查是否全部通过（`backend`、`frontend`、`agent-bridge`、`delivery-gate`）；
  本地 `run-release-check` 是否通过；`merge-delivery` 的本地门禁是否通过。

发现不一致时，经理拒绝验收，记录问题并分派正确角色返工。

## 11. 异常处理

| 情况 | 处理 |
| --- | --- |
| 需求不清晰或冲突 | 停止，PM 整理问题，经理请求用户澄清；不得自行假设 |
| 技术方案与需求冲突 | TL 停止并报告；经理请求用户决定；不得改变业务优先级 |
| Dev 发现方案不可行 | 停止并报告；经理分派 TL 修订方案并重新确认；不得自行改需求或扩大范围 |
| 代码审查不通过 | 经理分派 Dev 返工；TL 重新审查；相关审批按失效规则处理 |
| 测试发现缺陷 | QA 记录缺陷；经理分派 Dev 修复；TL 重审、QA 重测；`release` 审批失效 |
| 范围蔓延 | 停止，拆出新 `TASK-ID`；不得夹带 |
| bridge 不可用 | 停止分派，先修复 bridge；不得绕过 |
| 合并前检查失败 | 禁止合并；回到相应阶段返工并重新验证 |
| 合并后发现问题 | 新建修复任务，不得改写已合并任务的审批历史 |
| 任务取消 | manifest 置 `CANCELLED`，保留产物，关闭 PR，清理分支并记录原因 |
| 紧急修复 | 不降低审批和分支要求；可压缩沟通时间，但必须走同一流程 |

## 12. 安全与权限

- 最小权限：`allowed_tools` 只授予任务必需的命令；不得授予生产密钥、生产数据库或破坏性命令。
- 禁止 `rm -rf`、force push、直接推送 `main`、删除保护分支。
- 浏览器令牌只能存于 `sessionStorage`，不得写入 `localStorage`。
- 禁止提交 `.env`、令牌、密码、生产密钥或 `.agent-bridge/` 数据。
- Dex 静态用户和 `password` 仅限本地开发；生产必须使用公司 OIDC 和真实密钥。
- CI 中的 local 认证配置只用于无 IdP 的自动化测试，不得用于生产或共享环境。
- `.agent-bridge/` 日志可能包含业务信息；不得提交、外传或在 PR 中粘贴敏感内容。
- 审批记录只保存哈希和用户原话，不保存密钥或完整令牌。

## 13. 本轮“批准上线”的授权边界

用户本轮说 `批准上线` 时，只授权：

- 将已审批的 Draft PR squash merge 到 `main`。
- 执行本地或 CI 环境中的发布 dry-run。
- 合并后清理任务分支和 bridge 临时引用。
- 更新交付记录和收尾文档。

不授权：

- 真实生产部署。
- 生产数据库迁移或数据变更。
- DNS、证书、防火墙或生产配置变更。
- 使用生产密钥、生产账号或客户数据。
- 对外发布公告或通知客户。

真实生产发布必须由用户另行明确授权，并建立独立发布任务、发布方案和回滚验证。

## 14. 落地检查清单

- [x] `AGENTS.md` 提供经理制、四角色硬规则和制度入口。
- [x] 本手册定义角色边界、三个审批点、bridge、分支保护、交付状态机和异常处理。
- [x] 任务模板含可被 `tomllib` 解析的 TOML 元数据。
- [x] 交付目录说明定义 `manifest.toml`、`approvals.toml`、状态机和审批失效规则。
- [x] `agent-bridge` 工作流已落地；真实仓库的必需检查配置由经理执行 `protect-main`。
- [x] `delivery-gate` 工作流已落地；真实仓库的必需检查配置由经理执行 `protect-main`。
- [ ] 仓库分支保护已由经理在真实仓库执行 `protect-main`，管理员同样受约束。
- [ ] 首个任务完整走通 PM → TL → Dev → TL 审查 → QA → 用户 `批准上线`
  → `run-release-check` → squash merge → dry-run。

剩余缺口只在真实 GitHub 侧：经理必须在获得授权后执行 `protect-main` 配置分支保护，
确认四个必需 checks 实际生效。在真实分支保护生效前不得合并 PR，也不得宣称制度已
完全自动化执行。

## 附录 A：常用验证命令

校验任务模板 TOML：

```bash
python3 - <<'PY'
from pathlib import Path
import re
import tomllib

text = Path("docs/tasks/_TEMPLATE.md").read_text(encoding="utf-8")
match = re.search(r"<!--\n(.*?)\n-->", text, re.S)
if not match:
    raise SystemExit("未找到 HTML 注释包裹的 TOML 元数据")
data = tomllib.loads(match.group(1))
required = {
    "task_id", "spec", "role", "phase", "base_branch",
    "allowed_paths", "forbidden_paths", "depends_on",
    "allowed_tools", "timeout_seconds", "verification",
}
missing = required - data.keys()
if missing:
    raise SystemExit(f"缺少字段: {sorted(missing)}")
if data["role"] not in {"pm", "tl", "dev", "qa"}:
    raise SystemExit(f"非法 role: {data['role']}")
if not isinstance(data["timeout_seconds"], int) or data["timeout_seconds"] <= 0:
    raise SystemExit("timeout_seconds 必须为正整数")
print("TOML OK:", data["task_id"], data["role"], data["phase"])
PY
```

计算产物哈希：

```bash
shasum -a 256 docs/delivery/<TASK-ID>/requirements.md
shasum -a 256 docs/delivery/<TASK-ID>/design.md
shasum -a 256 docs/delivery/<TASK-ID>/test-report.md
shasum -a 256 docs/delivery/<TASK-ID>/release.md
```

合并前检查：

```bash
gh pr checks <PR-NUMBER>
gh pr view <PR-NUMBER> --json headRefOid,isDraft,mergeable,statusCheckRollup
```

## 附录 B：相关入口

- 任务契约：[`docs/tasks/README.md`](../tasks/README.md)、[`docs/tasks/_TEMPLATE.md`](../tasks/_TEMPLATE.md)
- 交付目录：[`docs/delivery/README.md`](../delivery/README.md)
- 任务桥：[`tools/agent_bridge/README.md`](../../tools/agent_bridge/README.md)
- Spec 驱动拆分：[`docs/07-Spec驱动开发任务拆分.md`](../07-Spec驱动开发任务拆分.md)
- 工程启动与验证：[`README.md`](../../README.md)
