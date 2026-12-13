# 开发经理手册

| 项目 | 内容 |
| --- | --- |
| 文档版本 | v1.2 |
| 生效日期 | 2026-12-13 |
| 适用对象 | Codex 开发经理；PM/TL/Dev/QA Claude Code 员工；仓库管理员 |
| 上游 | [Spec 驱动开发任务拆分](../07-Spec驱动开发任务拆分.md)、[SPEC-02 执行任务](../specs/SPEC-02-iam-and-data-scope/tasks.md)、[任务桥说明](../../tools/agent_bridge/README.md) |
| 硬规则入口 | [AGENTS.md](../../AGENTS.md) |
| 优化依据 | [附录 C：SPEC-03 交付时效复盘](#附录-cspec-03-交付时效复盘) |

## 1. 目的与效力

本手册把“Codex 开发经理 + PM/TL/Dev/QA 四类 Claude Code 员工”固定为可执行、可审计的仓库制度。它规定角色边界、任务契约、审批、分支保护、交付证据和异常处理。

效力顺序：

1. 用户的明确指令和业务决策记录。
2. 本手册的角色、审批、分支和安全硬规则。
3. Spec、任务契约和交付记录。
4. 员工报告与 bridge 状态。

任务契约不得放宽本手册的硬规则。发现冲突时，经理停止任务并修正契约；不得以“任务紧急”为由绕过审批、分支保护或角色边界。

### 1.1 效率原则

本手册不通过放宽审批、测试或安全边界来提速；提速来自缩短反馈环、减小任务包和减少无效等待。

- 一个 Spec 必须拆成多个可独立交付的 `TASK-ID`，不得把整个 Spec 压成一个任务。
- 先取得最短闭环证据，再扩展范围；每个阶段都必须在同一会话内留下可执行证据和报告。
- CI 未在审批绑定的精确 head 上通过时，不得请求用户审批。
- 同一失败现象连续两次修复无效时，停止盲试，重新分类根因并缩小复现范围。
- 用户等待与工程执行分开统计。工程节奏默认目标如下，超限时优先拆任务，而不是延长会话：

| 项目 | 默认目标 |
| --- | --- |
| 单个 `TASK-ID` | 不超过 1.5 人日、20 个变更文件、12 条验收标准、1 个可独立验收的垂直切片 |
| 单个员工 job | 30 分钟；45 分钟预警；超过 60 分钟必须说明为何不能拆分 |
| PM 需求 | 10 分钟 |
| TL 设计 | 15 分钟 |
| Dev 实现 | 30 分钟 |
| TL 审查 | 10 分钟 |
| QA 测试与证据 | 15 分钟 |
| CI 通过到发出审批申请 | 5 分钟 |
| 用户批准到完成合并 | 15 分钟 |

时间目标是拆分和预警信号，不是跳过验证的理由。迁移演练、真实 PostgreSQL 并发测试等必要工作可超过单项目标，但经理必须在任务契约或交付记录中说明原因，并写明超限项、实际用时和为何不能拆分；例外不得成为常态。拆分判定与五项触发条件见 §3.1。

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

- 格式：`<前缀>-<两位以上序号>`，例如 `T02-09`、`T03-02`、`MGR-01`。
- 一个 `TASK-ID` 只对应一个任务，不得复用。
- 依赖未验收时不得开始下游任务；在任务契约的 `depends_on` 中声明。
- `SPEC-XX` 是规格容器，不是任务编号。新任务必须映射到 `tasks.md` 中的一个
  `T03-xx` 切片；不得再创建覆盖整个 Spec 的 `SPEC-XX` 交付。
- 历史上的 `SPEC-03-01` 保留为一次完整链路验证，不作为后续任务包大小的先例。

任务出现以下任一情况时，经理必须在创建契约前拆分，不得先开工再补拆：

- 预计超过 1.5 人日或单个员工 job 超过 60 分钟。
- 预计修改超过 20 个文件或同时触及 3 个以上子系统。
- 验收标准超过 12 条，或包含两个以上可独立验收的业务能力。
- 同时需要数据库迁移、后端 API、前端页面和大规模回归，且任意一部分可单独交付。
- 无法在一个审批周期内完成“实现 → 审查 → 测试 → 审批包”闭环。

拆分证据必须写入 `tasks.md` 和任务契约，至少包含：命中的触发条件、拆分后的 `TASK-ID` 列表、各自范围与预期变更文件数。拆分必须在创建任务契约前完成，禁止“先开工再补拆”。

拆分后的任务仍遵循一任务、一分支、一 PR、一交付目录；禁止多个 TASK-ID 共用分支或交付目录。历史上的 `SPEC-03-01` 只作为验证记录，不作为任务包大小的先例。

### 3.2 任务契约

- 每个任务一个契约文件：`docs/tasks/<TASK-ID>-<slug>.md`。
- 必须使用 [`docs/tasks/_TEMPLATE.md`](../tasks/_TEMPLATE.md)，顶部 HTML 注释内包含 TOML 元数据。
- 必填字段：`task_id`、`spec`、`role`、`phase`、`base_branch`、`allowed_paths`、`forbidden_paths`、`depends_on`、`allowed_tools`、`timeout_seconds`、`verification`。
- 路径规则：以 `/` 结尾表示目录前缀，其他值表示精确文件路径；`forbidden_paths` 优先于 `allowed_paths`。
- 元数据是硬边界。经理分派前必须用 `tomllib` 校验语法，并人工检查角色、路径、依赖和验证命令。
- 正文必须包含：背景、目标、必读、交付物、禁止事项、验证、报告格式。
- 范围、验收标准、允许路径或技术边界变化时提升 `revision` 并记录原因；角色变化必须新建 `TASK-ID`。
- 仅因会话中断、预算耗尽或同一范围内继续写证据而恢复 job，不提升 `revision`；保持契约不变，
  使用 `--resume-session-id` 或同 revision 的续作契约。报告必须记录“续作原因”和“上一会话完成到哪一步”，
  统一口径见 §5.0。
- `verification` 必须是 bridge 可执行的非交互命令：不使用 `!` 否定前缀、复杂管道、
  重定向、交互式命令或依赖当前终端的隐式环境。需要否定断言时使用 `python3 -c` 或 `test`。
- `verification` 按“快速静态检查 → 定向测试 → 全量门禁”排序；单条命令默认不超过 5 分钟，
  全量测试只放在最后。每条命令都必须在 bridge 同一执行器中预检，禁止只在普通 shell 中验证。
- `timeout_seconds` 默认不超过 1800；1800～3600 必须在任务契约中说明原因（例如含全量测试或迁移演练）
  并写明预计耗时；超过 3600 必须证明任务无法进一步拆分并记录原因，不得以延长超时代替拆任务。

### 3.3 分支与交付

- 每任务一个分支：`task/<TASK-ID>`，从 `main` 创建。分支与 Draft PR 骨架在阶段 0 创建，见 §5.1；
  PM/TL 产物提交到该分支，`requirements`/`design` 审批绑定当时的精确 head。
- 每任务一个 Draft PR，目标分支为 `main`。阶段 0 由经理创建骨架并保持 Draft；实现提交、PR 标题/正文维护归 Dev，
  经理不得代替 Dev 实现。Draft→Ready 状态转换只由经理在 `H2` 上四个必需 checks 全绿后执行，该动作只改 PR 状态、
  不产生 commit、不扩大审批范围；其他时点任何角色不得标记 Ready。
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

### 4.1 请求审批的前置条件（两阶段 checks）

三个 gate 统一使用“审批绑定精确 head + 产物哈希已固定 + 经理独立验证”的口径。精确 head 指 Draft PR 当前
head commit；审批申请必须附该 head 的短 SHA。checks 按两个明确时点检查：

| 阶段 | 时点 | 精确 head 上必须满足 |
| --- | --- | --- |
| 第一阶段：请求审批 | 请求 `requirements`/`design`/`release` 任一 gate 的用户确认前 | `backend`、`frontend`、`agent-bridge` 三个代码 checks 为 `SUCCESS`；`delivery-gate` 只允许处于**预期的未就绪失败**；无 pending、无其他失败、无失败待重跑、无已知 flaky；产物哈希已固定；经理已独立验证。如需本地预检，只运行只读的 `delivery-gate` 诊断并核对失败类别。 |
| 第二阶段：合并前 | 用户批准 `release` 并形成 `H2` 后 | `H2` 上四个必需 checks（`backend`、`frontend`、`agent-bridge`、`delivery-gate`）全部为 `SUCCESS`；任一未通过即禁止合并。 |

“预期未就绪失败”的唯一判定口径：`delivery-gate` 仅因尚未到 release-ready 而失败，且每个失败项都属于
下列集合：

1. `manifest:status` 尚未到 `RELEASE_APPROVED`/`MERGED`。
2. `quality_gates` **尚未全部 `passed`**：既包括仍为 `pending`，也包括因上一轮审查或测试结论而为 `failed`、
   但当前精确 head 上已有对应角色通过结论（`code_review` 对应 TL `PASS`，`tests` 对应 QA 结果）。
   若当前 head 没有对应通过结论，该 `failed` 按真实失败处理，不得归入预期。
3. 必需材料尚未产出（缺失或为空）。
4. 前序 gate 尚未批准，或 `release` 事件尚未记录（`gate:release` / `release:commit` 缺失）。

下列任何错误都不是预期未就绪失败，必须视为真实失败并阻断审批或合并：契约缺失、多于一个、TOML 解析失败或
`task_id` 不匹配；`manifest.toml`/`approvals.toml` 缺失、为空或解析失败；`branch`/`base_branch` 与
`task/<TASK-ID>`/`main` 不一致，`release_mode` 不是 `dry-run`，`required_checks` 不是四个必需 checks；
审批绑定产物哈希不匹配或产物缺失；`release` 事件的 `commit_sha` 与 manifest `head_sha` 不一致或
`H1 -> H2` 绑定不成立；脚本异常、超时、权限错误、网络或基础设施失败；以及 `run-release-check` 中的
PR 形状、`pr_head`、`pr_not_draft`、`required_checks` 或契约 `verification` 失败。
不得把“预期未就绪失败”扩大为任意 `delivery-gate` 错误。

`delivery-gate` 的阶段语义：它要求 manifest 处于 `RELEASE_APPROVED`/`MERGED` 且全部材料与三个 gate 已批准，
因此在请求 `requirements`/`design`/`release` 审批前必然未就绪，此时只要求该失败是“预期的未就绪失败”，
不得把其他错误当作预期。`release` 审批绑定的是 `H1` 上“三个代码 checks 全绿 + `delivery-gate` 预期未就绪失败”；
用户批准形成 `H2` 后，才要求 `H2` 上四 checks 全绿方可合并。

`run-release-check` 只用于合并前：它要求 manifest 已 `RELEASE_APPROVED`、`release` 事件已批准且哈希匹配、
`quality_gates` 全 `passed`、PR 非 Draft、四个必需 checks 全绿，并逐条执行契约 `verification`。
因此审批前**禁止运行 `run-release-check`**，也不得声称它已通过。唯一顺序是
`H2 → 四个必需 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery`。
如需在审批前做本地预检，只能运行只读的 `delivery-gate` 诊断（与 CI 同一 `validate_delivery`）：

```bash
backend/.venv/bin/python tools/agent_bridge/bridge.py delivery-gate <TASK-ID> --head-sha <H1> --json
```

该命令在审批前预期以非零退出；判定标准不是“退出码为 0”，而是“每个失败项都可归入上面的预期集合”。
若未来要求请求审批前四 checks 全部 `SUCCESS`，必须先改造 `delivery-gate` 的 gate-aware 模式，
不能在本手册内放宽或字面执行。

`quality_gates.delivery_gate = passed` 是经理在 `H1` 上依据静态证据链写入的门禁**输入声明**，不是
`run-release-check` 的输出。证据链为：manifest 状态为 `RELEASE_APPROVED` 且 `head_sha = H1`；七份必需材料
齐全且非空；`requirements`/`design` 已批准且哈希匹配；`release` 已批准，`test-report.md`/`release.md`
哈希匹配且 `commit_sha = H1`；`required_checks` 为四项，`release_mode = dry-run`。推送前核对工作区只有两个
元数据文件，推送后核对 `H2^ = H1` 且 `H1..H2` 只改 `approvals.toml`/`manifest.toml`。该声明是否真实，
由两次独立执行验证：`H2` 上的 `delivery-gate` CI 与 Ready 后的 `run-release-check`。不得用它反推
`run-release-check` 已通过，也不能为了让 `H2` 变绿而虚构 `quality_gates`。

- CI 正在运行、失败、等待重跑或存在未解决审查意见时，禁止请求审批，也禁止要求用户“先批准、后修复”。
- 审批绑定产物哈希；`release` 另绑定代码提交 `H1`。审批后只能追加 `approvals.toml`/`manifest.toml` 元数据提交 `H2`；
  不得修改代码、测试、报告或发布清单来“顺手修正”。
- SPEC-03 反例保留：2 次 `frontend` CI 失败、1 次 `release` 审批因测试修复而失效，均说明审批前必须完成精确 head 检查。

### 4.2 审批申请包

每次审批请求应控制在 12 行以内，固定包含：

1. `TASK-ID`、当前 revision 和审批 gate。
2. 绑定产物名与 SHA-256 前 12 位；三个 gate 均附精确 head 短 SHA，`release` gate 另附 `H1` 短 SHA。
3. `git diff --stat` 摘要和 AC 覆盖结论；`release` gate 必须注明“审批覆盖 PR 完整 diff，同时包含 v1.1 与 v1.2，
   `main` 尚无 v1.1 基线”。
4. 实际执行的测试/迁移/CI 结果：三个 gate 均列出三个代码 checks（`backend`、`frontend`、`agent-bridge`）为
   `SUCCESS` 与 `delivery-gate` 的预期未就绪状态；`release` gate 另注明“`H2` 上四个必需 checks 全绿才可合并”
   的判定条件；不得预先声称 `delivery-gate` 已 `SUCCESS`，也不得声称 `run-release-check` 已在审批前通过
   （审批前禁止运行该命令）。
5. 剩余风险、明确的非目标和回滚方式。
6. 一句明确的请求，例如：“如同意请回复 `批准上线`。”

审批包应由经理在适用 checks 转绿后 5 分钟内发出；超过 5 分钟需说明原因。员工必须在预计用时 80% 前停止
扩展实现或测试，最后 20% 用于写报告、核对 diff 和整理证据；80% 节点适用于 PM/TL/Dev/QA 全部角色，
统一口径见 §5.0。用户批准后直接进入
`H2 → 四个必需 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery`，
不得在同一阶段再新增说明性改动。

## 5. 端到端流程

### 5.0 通用执行节奏

- 每个 `TASK-ID` 同一时间只保留一个主阶段；不同 TASK-ID 只有在路径不重叠、
  迁移顺序明确、依赖已满足时才可并行，最多同时两个活动交付。
- 前端可在 API 契约冻结后，使用类型定义和 MSW/fixtures 与后端并行；共享迁移、
  同一文件或同一交付目录不得并行。
- 阶段交接以磁盘产物为准，不以员工口头总结为准。产物未落盘、验证未执行或 commit 不明确时，
  交接无效。
- **80% 收口**：员工必须在预计用时的 80% 前停止扩展实现或测试，保留最后 20% 写报告、核对 diff 和发布证据；
  不得把补证据留给下一次独立会话。80% 节点适用于 PM/TL/Dev/QA 全部角色。
- **同一 revision 续作**：因预算耗尽、会话中断或证据未写完而恢复时，若范围、AC、允许路径和技术边界均未变化，
  必须保持 revision 不变并使用 `--resume-session-id` 或同 revision 续作；报告必须记录“续作原因”和
  “上一会话完成到哪一步”，不得为补证据另开业务 revision，也不得降低证据要求。
- **revision 提升**：范围、AC、允许路径或技术边界变化时提升 revision 并记录原因；角色变化必须新建 `TASK-ID`。
- **两次无效停止**：同一失败现象连续两次修复无效时，禁止第三次盲试；必须改为最小复现、缩小范围、拆任务或
  重新设计测试策略，并在报告中记录两次假设与证据。
- 经理按 5～10 分钟间隔查看 job；超过 15 分钟无新事件时检查日志，超过 45 分钟未完成时评估是否拆分或取消。

### 5.1 阶段 0：立项与任务契约

1. 经理读取用户需求、相关 Spec、`tasks.md` 和现有实现；确认前置任务已验收。
2. 选择 `tasks.md` 中一个可独立验收的切片；按 §3.1 检查文件数、AC 数、子系统和预计 duration。
3. 分配 `TASK-ID`，从模板创建任务契约，填写元数据和正文。
4. 在契约中写清角色边界、允许路径、禁止路径、依赖、工具白名单、超时和验证命令。
5. 创建 `docs/delivery/<TASK-ID>/manifest.toml`，状态为 `DRAFT`；创建 `approvals.toml`，三个 gate 均为 `pending`。
6. 从 `main` 创建 `task/<TASK-ID>` 分支并打开目标为 `main` 的 Draft PR 骨架，把分支名、PR 编号和 URL 写入 manifest；
   PR 保持 Draft。后续 PM/TL 产物提交到该分支，Dev 使用同一分支和 PR 实现，经理不得代替 Dev 实现。
   此时不得标记 Ready；Ready 只在 `H2` 上四个必需 checks 全绿后由经理执行，其他时点任何角色不得标记 Ready。
7. 用 `tomllib` 校验契约元数据，检查路径语义和依赖；校验命令见附录 A。
8. 运行 `bridge.py doctor --json`，确认 Git、gh、Claude CLI、Python、worktree 根和 `.agent-bridge/` 均正常。
9. 确认主 worktree 干净，记录 `origin/main` base SHA；用 bridge 同一解析器预检所有 `verification` 命令的语法和预期耗时。
10. 通过 bridge 提交 PM 任务，记录 job ID 到 `manifest.toml` 的 `bridge_job_ids`。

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
4. 会改变范围或 AC 的开放问题必须在需求审批前关闭；仅影响后续任务的选项列为“范围外/非目标”，不能带入设计阶段等待决定。
5. 经理检查需求是否完整、可测试、无范围膨胀，并把必要的开放问题一次性交用户澄清，避免逐轮追问。
6. 经理先按 §4.1 确认精确 head 的 checks、产物哈希和独立验证均已就绪，再按 §4.2 发出 `确认需求` 申请包。
7. 用户明确确认后，经理立即计算 `requirements.md` 的 SHA-256，向 `approvals.toml` 追加 `requirements` approved 事件，把 manifest 状态改为 `REQUIREMENTS_APPROVED`。
8. 用户要求修改时，PM 只修改受影响章节；范围或 AC 变化时提升 revision。未确认前不得启动 TL 设计。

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
   - CI 风险与测试稳定性策略，包括慢交互、flaky 重试策略和单测耗时预算。
   - 并行实现计划：哪些前后端切片可独立开发，各自允许路径和预计变更文件数。
   - 发布、回滚和兼容性。
   - 风险、未决问题和依赖。
3. TL 不得改变业务优先级或需求范围。发现需求冲突时停止并报告经理，由用户决定。
4. 涉及可写数据的方案必须明确并发不变量和对应测试，例如“恰好一个成功、失败方冲突、版本只递增一次”；不得只写“使用事务”或“加锁”。
5. 涉及复杂前端交互的测试必须给出确定性策略：优先 `fireEvent` 驱动 antd 下拉/表单，测试主题关闭 motion/wave，
   不打开不必要的 DatePicker 弹层，不使用固定 `sleep`、跳测试或放大超时来掩盖慢交互。
6. 经理检查方案是否覆盖需求、边界是否清楚、迁移和回滚是否可执行，并按 §3.1 复核切片大小；
   方案超出任务包上限时，经理拆分 TASK-ID，而不是要求 Dev 在一个会话内完成。
7. 经理先按 §4.1 确认精确 head 的 checks、产物哈希和独立验证均已就绪，再按 §4.2 发出 `确认技术方案` 申请包。
8. 用户明确确认后，经理计算 `design.md` 的 SHA-256，追加 `design` approved 事件，把 manifest 状态改为 `DESIGN_APPROVED`。
9. 方案后续变化时，必须使 `design` 和 `release` 审批失效，并重新确认。

### 5.4 阶段 3：Dev 实现

1. 经理创建 Dev 任务契约：
   - 允许路径只包含本任务产品代码、单元测试和 `implementation.md`。
   - 禁止路径包含需求、设计、其他角色产物、`manifest.toml`、`approvals.toml`、`.github/`、`tools/agent_bridge/`、`main` 写操作。
   - 工具白名单只授予读取、编辑、运行测试和发布任务分支所需命令。
   - 任务包按 §3.1 控制在 30 分钟目标内；迁移、后端 API、前端页面或大规模回归不应压进一个 Dev job。
2. Dev 使用阶段 0 已创建的 `task/<TASK-ID>` 分支和 Draft PR，按已批准方案实现代码和单元测试；
   不再重复从 `main` 创建分支，实现提交和 PR 状态维护归 Dev。
3. Dev 开发时先运行受影响的定向测试，只在交接前运行一次完整门禁；不得每改一个文件就重复跑全量套件。
4. Dev 实际运行契约中的 `verification`，在 `implementation.md` 记录修改文件、验证结果、与方案的偏差和风险。
   到预计用时的 80% 时停止扩展实现，优先完成证据和交接。
5. Dev 使用 Conventional Commits 提交，推送到阶段 0 已创建的 `task/<TASK-ID>` 分支，并**更新既有 Draft PR**
   的标题/正文；不得重复创建 PR 或分支：
   - PR 标题包含 `TASK-ID` 和 scope。
   - PR 正文引用任务契约、Spec、交付目录和审批文件。
   - PR 保持 Draft，不得自行标记 Ready、merge 或推送 `main`。
6. Dev 不得 force push、rebase 已发布分支、修改需求或设计、扩大范围、修改其他角色产物。
   测试不稳定时修复交互确定性，不得通过提高 timeout、跳过用例或固定 sleep 通过。
7. 经理通过 bridge 监控状态；`SUCCEEDED` 后必须：
   - 检查 bridge result 和 `claude-stderr.log`。
   - 审查 `git diff main...task/<TASK-ID>` 或 PR diff。
   - 独立运行验证命令。
   - 核对只修改了允许路径，没有写入密钥或生成物。
   - 等待当前 PR head 上的三个代码 checks（`backend`、`frontend`、`agent-bridge`）；
     `delivery-gate` 的预期未就绪失败不阻断进入 TL 审查，其他代码 checks 失败先回 Dev 修复。
8. 实现和三个代码 checks 通过后，manifest 状态改为 `IN_REVIEW`，分派 TL 代码审查。
9. 需要返工时，经理明确失败类别：测试确定性、实现缺陷、设计缺陷或范围变化。仅在同一契约范围内继续时保留 revision；
   范围、AC、允许路径或技术边界变化时创建新 revision。不得静默复用已失效 job。

### 5.5 阶段 4：TL 代码审查

1. TL 读取需求、设计、实现 diff、测试和 `implementation.md`，产出 `code-review.md`。
2. 审查至少覆盖：
   - 与需求和设计的一致性，是否有范围蔓延。
   - 正确性、边界条件、错误处理。
   - 权限、数据范围、越权防护。
   - 迁移安全、幂等、并发和事务。
   - 测试是否覆盖验收标准和负例。
   - 测试确定性、实际耗时和是否掩盖 flaky 失败。
   - 日志、审计和敏感信息。
   - 代码风格、可维护性和不必要复杂度。
3. `code-review.md` 必须给出明确结论：`PASS` 或 `CHANGES_REQUESTED`；发现必须包含严重级别、`file:line` 和证据。
4. TL 不直接修改代码；需要修改时由经理分派 Dev 返工。
5. TL 必须核对 PR head 的 CI 结果；三个代码 checks（`backend`、`frontend`、`agent-bridge`）为 `SUCCESS`
   且 `delivery-gate` 仅为预期未就绪失败时，才可给出 `PASS`；任一真实失败或未完成时不得给出 `PASS`。
6. Dev 推送新 commit 后，TL 必须重新审查，更新 `code-review.md`；旧审查结论失效。复审先看增量 diff，
   但必须重新确认受影响的 AC、测试和 CI。
7. 只有结论为 `PASS`、三个代码 checks 全部成功且 `delivery-gate` 为预期未就绪失败，才能进入 QA；
   manifest 状态改为 `IN_QA`。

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
4. QA 必须把测试报告和发布清单写完后再结束 job；不得把“补证据”留给下一次独立会话。
   预计预算不足时，在 80% 用尽前停止扩展测试并完成现有证据。
5. 已知或疑似 flaky 的测试必须在不放大超时、不跳过、不固定 `sleep` 的前提下修复交互确定性；
   复杂 UI 文件连续运行 5 次通过，且单用例默认不超过 5 秒、单测试文件不超过 10 秒。
6. 经理独立运行关键测试，核对测试报告、PR head、CI run 和实际 commit 一致；
   请求发布审批前，`H1` 上三个代码 checks（`backend`、`frontend`、`agent-bridge`）必须为 `SUCCESS`，
   `delivery-gate` 只允许是预期未就绪失败（每项均属 §4.1 的预期集合），并确认必需材料已如实落盘；
   如需本地预检，只运行只读 `delivery-gate` 诊断，**禁止运行 `run-release-check`**，也不得声称它已通过；
   `quality_gates` 的 `passed` 声明按 §4.1 证据链在用户批准后才写入，审批前不得提前置为 `passed`；
   禁止在代码 checks 失败或 pending 时请求审批。
7. 经理按 §4.2 发出 `批准上线` 申请包，并在申请包中写明实际交付范围与审批覆盖
   （`main` 尚无 v1.1 基线，本 PR 同时交付 v1.1 与 v1.2，`release` 审批覆盖完整 diff）。
8. 用户明确确认后，经理：
   - 计算 `test-report.md` 和 `release.md` 的 SHA-256。
   - 记录当前代码提交 `H1`（当时 PR head）作为审批 commit。
   - 追加 `release` approved 事件，`commit_sha = H1`。
   - 把 manifest 状态改为 `RELEASE_APPROVED`，`head_sha = H1`。
   - 按 §4.1 静态证据链在同一份 `manifest.toml` 中把 `quality_gates` 的三项均置为 `passed`；
     这是门禁输入声明，不是 `run-release-check` 的输出。
   - 推送前核对工作区改动只有 `approvals.toml` 与 `manifest.toml`；用 `publish-stage` 提交这两个文件，
     形成 `H2`。这是审批后唯一允许的提交，不得夹带代码、测试、报告或发布清单。
   - 推送后核对 `H2^ = H1`，且 `H1..H2` 只改这两个元数据文件（`release_binding_valid` 成立）。
9. `H2` 推送后立即等待四个必需 checks 全部 `SUCCESS`。除基础设施故障外，禁止用 rerun 掩盖失败；
   四 checks 全绿后由经理把 Draft PR 标记 Ready（只改 PR 状态，不产生 commit，不改变 `H2` head），
   随后运行 `run-release-check TASK-ID`，通过后再用 `merge-delivery` 合并；Ready 后禁止新增 commit；
   任一 check 失败说明 `H1` 上的判断不可靠，必须修复并重新审批。
10. 任何代码、测试报告或发布清单变化，或 `H2` 不是紧邻 `H1` 的元数据提交，都会使
   `release` 审批失效；必须重新测试和重新批准。

### 5.7 阶段 6：合并、dry-run 与收尾

合并前检查（固定顺序：`H2` 四 checks 全绿 → 经理标记 Ready → `run-release-check` → `merge-delivery`）：

- `release` gate 当前状态为 `approved`。
- `approvals.toml` 中的 `commit_sha` 等于 manifest `head_sha`（代码提交 `H1`），
  且 `release_binding_valid` 接受 `H1` 到 PR `head_sha`：允许 PR head 为 `H1`
  或紧邻 `H1`、仅修改 `approvals.toml`/`manifest.toml` 的元数据提交 `H2`。
- `backend`、`frontend`、`agent-bridge`、`delivery-gate` 检查在 `H2` 上全部通过。
- PR 已由经理在 `H2` 四 checks 全绿后标记 Ready；Draft PR 不得合并
  （`merge-delivery` 会拒绝 Draft PR）。
- 没有未解决的 `CHANGES_REQUESTED`、失败测试或阻塞项。
- PR 只包含允许路径，不含密钥、生产配置或无关改动。
- PR 正文与实际验证结果一致。
- 经理已在标记 Ready 后运行 `run-release-check TASK-ID`，本地交付门禁、PR head、四个必需 checks
  和契约 `verification` 全部通过，且交付文件未被该检查修改；审批前不得运行该命令。

执行：

1. 经理使用 `merge-delivery`（内部复用本地交付门禁）执行 squash merge，把 PR
   合并到 `main`，并在 `main` 上形成一个任务提交。合并命令失败或门禁不通过时，
   本地 `main` 不得被修改。
2. 合并后立即核对 PR 状态、`merged_commit` 和 `origin/main`，不要仅凭命令退出码判断。
3. 记录 `merged_commit`，把 manifest 状态改为 `MERGED`。
4. 按 `release.md` 执行发布 dry-run；只允许构建、测试、迁移演练和回滚演练，不连接生产。
5. 把 dry-run 证据写入 `release.md` 或交付记录，更新 manifest 为 `CLOSED`。
6. 在清理前保存一次最终 `delivery-status TASK-ID --json` 快照（至少保留 gate、manifest、
   merged_commit 和 cleanup 字段），再执行关闭与清理。
7. 清理任务分支和 bridge 临时数据引用；保留审计记录。
8. 如有遗留风险，写入交付目录和任务报告，不得静默丢失。

若检查失败或 `release_binding_valid` 不接受审批 `commit_sha` 与 PR `head_sha`
（只允许相等或紧邻的元数据提交），禁止合并；回到相应阶段返工。新 commit 必须
重新审查、测试和审批。

快速收尾失败处理（四类异常的标准恢复路径见 §6.5）：

- `merge-delivery` 返回非零时，禁止直接重试 merge，也禁止改写本地 `main`。先运行 `gh pr view` 和 `git fetch origin`：
  PR 已 `MERGED` 时，说明合并已成功，只需补齐 bridge/manifest 的合并与清理记录，
  并把原因写入 `merge_reconciliation`；PR 仍 `OPEN` 时才排查门禁或网络。
- `git ls-remote` 或远端分支删除超时但 `gh` 可用时，禁止反复重试同一网络命令或跳过远端清理；
  改用 `gh api` 核对并删除远端引用，并记录 `remote_method`。
- 当前 bridge 的 `cleanup-delivery` 会删除 worktree；清理后禁止再运行 `delivery-status`，
  以免 bridge 在已删除路径补建占位文档。收尾后的审计使用清理前快照和
  `.agent-bridge/deliveries/<TASK-ID>/delivery.json`，并单独修复 bridge。
- `cleanup-delivery` 必须是最后一步；清理结果写入 bridge 记录，并核对本地分支、远端引用和 worktree 均不存在。

## 6. Bridge 操作规范

### 6.1 前置条件

- 仓库已初始化 Git，当前分支和基线正确。
- `backend/.venv` 存在，`backend/.venv/bin/python` 可执行。
- `.agent-bridge/` 可写且已被 `.gitignore` 忽略。
- Claude Code CLI 可用；bridge 的 `status`/`list` 能正常返回。
- 每个任务开始前运行 `bridge.py doctor --json`，并记录失败项；不得在已知工具不可用时继续分派。
- 确认主 worktree 干净、`origin/main` 可读取、没有遗留的活动交付或超时 worktree。
- 必须用 bridge 同一命令解析器预检全部 `verification`；预检失败不得分派。复杂 shell 语法会直接失败，
  不能等到合并前才发现；否定断言用 `python3 -c` 或 `test` 改写。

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
- 按任务大小设置 `--max-budget-usd`；预算应覆盖实现、验证和写证据，不能只覆盖编码。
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
- `FAILED`：读取 `result`、`claude-stderr.log` 和 `runner.log`，定位原因。契约、范围、AC 和允许路径未变时，
  使用 `--resume-session-id` 恢复同一 revision；只有范围、验收或技术边界变化才创建新 revision。
- 同一员工在同一 revision 内续作时，必须在报告中记录“续作原因”和上一会话完成到哪一步。
- `CANCELLED`：记录取消原因、已产生产物和是否需要新任务。
- 任务超时或长时间无进展：先 `status` 和 `result`。15 分钟无事件时检查日志；45 分钟未完成时评估拆分；
  60 分钟仍无法说明剩余工作时 `cancel`，记录原因后按更小任务重新分派。
- 同一错误现象连续两次修复无效时，禁止第三次盲试；改为最小复现、缩小范围或重新设计测试策略。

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

### 6.5 工具异常快速恢复

四类异常的“禁止 / 允许 / 记录”口径如下。禁止动作不得以效率或收尾为由放宽。

| 现象 | 禁止 | 允许 | 记录 |
| --- | --- | --- | --- |
| `verification` 含 `!`、复杂管道或重定向 | 换普通 shell 绕过门禁；把失败解释为环境问题 | 改写为 bridge 支持的 argv/`&&`/`cd` 形式；否定断言用 `python3 -c` 或 `test`；重新预检 | 失败命令与改写后的命令 |
| `merge-delivery` 返回非零 | 直接重试 merge；改写本地 `main` | 先 `gh pr view` 与 `git fetch origin`；PR 已 `MERGED` 只补 bridge/manifest 记录；仍 `OPEN` 才排查门禁或网络 | `merge_reconciliation` |
| `git ls-remote` 或远端分支删除超时 | 反复重试同一网络命令；跳过远端清理 | 用 `gh api` 读取/删除 `git/ref/heads/task/<TASK-ID>`；记录所用通道 | `remote_method` |
| `cleanup-delivery` 后状态读取异常 | 清理后继续运行 `delivery-status`；让 bridge 补建占位文档 | `cleanup-delivery` 作为最后一步；审计使用清理前快照与 `.agent-bridge/deliveries/<TASK-ID>/delivery.json`；单独修复 bridge | 清理前快照与异常现象 |

job 写证据前预算耗尽按 §5.0 同 revision 续作；CI 因同一测试再次失败按 §5.6 与 §11 修复确定性，不得只 rerun 或放大 timeout。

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
- `run-release-check` 只在 `H2` 四 checks 全绿并标记 Ready 后、合并前运行，审批前禁止运行；
  `merge-delivery` 在调用 gh 前复用同一本地交付门禁，不能只依赖 manifest 字符串和 GitHub checks。
- `release` 审批必须基于精确 `H1` 上三个代码 checks 全绿且 `delivery-gate` 为预期未就绪失败；
  合并必须基于 `H2` 上四个必需 checks 全绿；不得基于旧 run、pending run 或“本地跑过”请求用户批准。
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
- 用户批准后进入快速合并路径：`publish-stage` 生成 `H2` → 等待四个必需 checks 全绿 →
  经理标记 Ready → `run-release-check` → `merge-delivery`。此路径不再夹带文档润色、测试优化或实现修改。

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
- `git diff --stat` 是否超过任务包上限；超过 20 文件、3 个子系统或无法一句话说明交付时，
  停止验收并拆分后续工作，不得继续在失控任务上加提交。
- 是否修改需求、设计、迁移、workflow、bridge 或其他角色产物。
- 是否包含密钥、令牌、生产配置、调试后门或大体积生成物。
- 实现是否与已确认需求和设计一致，是否有范围蔓延。
- 测试是否真实覆盖验收标准和负例，是否存在跳过、空断言或只测 happy path。
- 测试是否存在 flaky 风险、过高的 timeout、固定 `sleep` 或依靠 rerun 才能通过；复杂 UI 测试是否做过稳定复跑。
- 验证命令是否实际执行，输出是否与报告一致。
- 迁移是否新增 revision，是否验证升级/回退，是否修改已应用迁移。
- 权限是否来自 `/me.allowedActions`，数据范围是否在 SQL 层过滤。
- PR 正文、分支、commit 和审批是否一致。
- 按阶段核对 CI：`IN_REVIEW`/`IN_QA` 阶段只要求三个代码 checks（`backend`、`frontend`、`agent-bridge`）
  为 `SUCCESS`，`delivery-gate` 的预期未就绪失败不算验收失败；release/合并阶段才要求 `H1` 上三个代码
  checks `SUCCESS` 且 `delivery-gate` 为预期未就绪失败、`H2` 上四个必需 checks 全绿。
- 审批前的 `delivery-gate` 失败是否只属于 `quality_gates` 尚未全部 `passed` 等预期集合；是否未运行、
  也未声称 `run-release-check` 已通过。
- 本地 `run-release-check` 是否在标记 Ready 之后、合并之前通过；`merge-delivery` 的本地门禁是否通过。
- Draft PR 是否只在 `H2` 四 checks 全绿后由经理标记 Ready，其他时点无任何角色提前标记；Ready 后有无新 commit。
- CI 结果是否来自审批绑定的精确 head；`H1` 与 `H2` 是否紧邻，审批哈希是否仍匹配。
- 员工报告是否在 80% 预算节点完成；job 是否因缺少证据或反复返工而需要同 revision 恢复。

发现不一致时，经理拒绝验收，记录问题并分派正确角色返工。

## 11. 异常处理

| 情况 | 处理 |
| --- | --- |
| 需求不清晰或冲突 | 停止，PM 整理问题，经理请求用户澄清；不得自行假设 |
| 技术方案与需求冲突 | TL 停止并报告；经理请求用户决定；不得改变业务优先级 |
| Dev 发现方案不可行 | 停止并报告；经理分派 TL 修订方案并重新确认；不得自行改需求或扩大范围 |
| 代码审查不通过 | 经理分派 Dev 返工；TL 重新审查；相关审批按失效规则处理 |
| 测试发现缺陷 | QA 记录缺陷；经理分派 Dev 修复；TL 重审、QA 重测；`release` 审批失效 |
| CI 测试 flaky 或超时 | 先分类为测试确定性、环境或产品缺陷；修复确定性并连续复跑，禁止只 rerun、跳测试或放大 timeout |
| 审批时 CI 未绿 | 不发送审批申请；回到 Dev/TL/QA 修复，确保审批绑定精确 head |
| 员工预算在写证据前耗尽 | 同一 revision 恢复同一角色会话补证据；不得另开业务 revision 或降低证据要求 |
| 范围蔓延 | 停止，拆出新 `TASK-ID`；不得夹带 |
| bridge 不可用 | 停止分派，先修复 bridge；不得绕过 |
| 合并前检查失败 | 禁止合并；回到相应阶段返工并重新验证 |
| 合并命令非零但 PR 已合并 | 以 PR 状态为准补齐 bridge/manifest 记录，禁止重复 merge；记录 `merge_reconciliation` |
| 收尾后状态读取异常 | 停止继续查询；使用清理前快照和 `delivery.json` 审计，并单独修复 bridge |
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

- 将已审批且已标记 Ready 的 PR squash merge 到 `main`（Draft PR 不可直接合并）。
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
- [x] SPEC-03-01 已完整走通 PM → TL → Dev → TL 审查 → QA → 用户 `批准上线`
  → `run-release-check` → squash merge → dry-run，并完成时效复盘。
- [x] v1.1 增加任务切片上限、CI 绿后审批、审批申请包、同 revision 续作和快速收尾规则。
- [x] v1.2 把 checks 改为两阶段口径：请求审批前三个代码 checks 全绿 + `delivery-gate` 预期未就绪失败，
  `H2` 后四个必需 checks 全绿才可合并；Draft PR 只在 `H2` 四 checks 全绿后由经理标记 Ready；
  Dev 更新既有 Draft PR、不重复创建；80% 收口、同 revision 续作和两次无效停止集中到 §5.0；
  四类 bridge 异常改为“禁止/允许/记录”表；附录 C 修正数据来源口径。
- [x] v1.2 Revision 5 关闭复审 N1～N4：审批前不再运行或声称 `run-release-check`（N1）；
  快速路径包含“四个必需 checks 全绿 → 经理标记 Ready → `run-release-check` → `merge-delivery`”（N2）；
  “预期未就绪失败”覆盖 `quality_gates` 尚未全部 `passed` 且不吞掉真实失败（N3）；
  §3.3 区分 Dev 维护 PR 标题/正文与经理独占 Draft→Ready（N4）。
- [ ] 仓库分支保护已由经理在真实仓库执行 `protect-main`，管理员同样受约束。
- [ ] 下一个任务按 `tasks.md` 的 `T03-xx` 切片执行，验证 1.5 人日/20 文件/60 分钟任务包上限有效。
- [ ] 修复 bridge 的 `cleanup-delivery` 后置状态读取缺陷，并补充回归测试。

SPEC-03 证明完整链路可以执行，也暴露了“Spec 级超大任务、审批后才发现 flaky CI、
证据冒烟后另开会话、收尾工具二次写状态”等问题。v1.2 规则立即生效；下一任务用于验证
拆片和快速闭环效果，不能把 SPEC-03 的执行时间当作正常基线。

真实 GitHub 侧仍需确认分支保护已由经理执行 `protect-main`，四个必需 checks 实际生效。
在真实分支保护生效前不得合并 PR，也不得宣称制度已完全自动化执行。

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

检查任务包大小：

```bash
git diff --stat origin/main...HEAD
git diff --name-only origin/main...HEAD
```

输出交付的 job 用时，用于发现拆分不足或等待过长：

```bash
backend/.venv/bin/python - <<'PY'
import json
from datetime import datetime
from pathlib import Path

task_id = "SPEC-03-01"
record = json.loads(
    (Path(".agent-bridge/deliveries") / task_id / "delivery.json").read_text()
)
total = 0.0
for job_id in record["job_ids"]:
    status_path = Path(".agent-bridge/jobs") / job_id / "status.json"
    status = json.loads(status_path.read_text())
    started = datetime.fromisoformat(status["started_at"])
    finished = datetime.fromisoformat(status["finished_at"])
    minutes = (finished - started).total_seconds() / 60
    total += minutes
    print(f"{job_id} {status.get('role', ''):4} {minutes:5.1f}m {status.get('title', '')}")
print(f"total={total:.1f}m")
PY
```

## 附录 B：相关入口

- 任务契约：[`docs/tasks/README.md`](../tasks/README.md)、[`docs/tasks/_TEMPLATE.md`](../tasks/_TEMPLATE.md)
- 交付目录：[`docs/delivery/README.md`](../delivery/README.md)
- 任务桥：[`tools/agent_bridge/README.md`](../../tools/agent_bridge/README.md)
- Spec 驱动拆分：[`docs/07-Spec驱动开发任务拆分.md`](../07-Spec驱动开发任务拆分.md)
- 工程启动与验证：[`README.md`](../../README.md)

## 附录 C：SPEC-03 交付时效复盘

复盘日期：2026-12-13。

数据来源口径：下列数据按 v1.1 附录记录（提交 `aef9176`）与
[`SPEC-03-01/test-report.md`](../delivery/SPEC-03-01/test-report.md) revision 13 整理。
`.agent-bridge/deliveries/SPEC-03-01/delivery.json` 在本 worktree 不可读，本任务未现场复核逐 job
时长；每项数字沿用上述两份已入库材料，未凭推测改写。若需逐 job 精确时长，由经理在可访问 bridge 数据的环境中补充核对。

| 指标 | 实际 |
| --- | --- |
| bridge job 数 | 13 个 bridge job |
| 纯 agent 执行时长 | 约 118 分钟 |
| 角色分布 | Dev 59.7m、QA 31.5m、TL 23.9m、PM 2.9m |
| 交付规模 | 相对于基线约 73 个文件、13,533 行新增 |
| 返工 | 1 次并发缺陷返工、2 次前端 CI 失败、6 个 QA job（初始测试 + 5 次返工/补证据） |
| 审批 | 1 次 `release` 审批因测试修复失效，重新请求用户批准 |
| 等待 | 首次 QA 结束到恢复 QA 约 8 小时 54 分；不计入 agent 执行时长 |

主要耗时原因与 v1.2 对策：

| 原因 | 证据 | v1.2 对策 |
| --- | --- | --- |
| 一个 Spec 被压成一个超大任务 | 73 个文件、9 条 AC、后端/前端/迁移/回归全在同一交付 | §3.1 强制按 `T03-xx` 切片，设置 1.5 人日、20 文件、12 AC、60 分钟上限 |
| 首次实现后才发现并发丢失更新 | TL 首审 `PASS` 后发现编辑/启停并发错误，额外一轮 Dev 和 TL 复审 | §5.3 要求写出并发不变量与负例测试；§5.5 将并发证据列为必审 |
| 审批后才暴露 flaky CI | `FxRatesPage` 两次 frontend CI 失败，`release` 审批失效 | §4.1/§5.6 要求精确 head 三个代码 checks 全绿且 `delivery-gate` 为预期未就绪失败后才请求审批 |
| 测试慢路径反复优化 | `userEvent` → `fireEvent` → 去掉 DatePicker 弹层/动效，经历多个 QA revision | §5.3/§5.6 将 UI 确定性、单用例/文件耗时预算前置到设计和 QA |
| QA 在写证据前预算耗尽 | 后续会话主要用于补 revision 10/13 证据 | §5.0/§6.3 要求 80% 节点收口，同 revision 恢复补证据 |
| bridge/网络异常拖慢收尾 | `! rg` 不被 verification 解析；merge 成功后分支删除失败；`git ls-remote` 超时 | §3.2、§5.7、§6.5 增加命令预检、合并状态优先判断和 `gh api` 恢复路径 |
| 收尾后仍查询状态触发占位文档 | cleanup 后 `delivery-status` 在已删除 worktree 补建 manifest/approvals | §5.7/§6.5 要求先保存快照、cleanup 最后执行，并单独修复 bridge |

SPEC-03 的 118 分钟纯执行时间仍是基线，而不是目标。拆成独立切片后，单个任务的工程闭环
（不含用户审批等待）应控制在 2 小时以内；无法满足时先拆分，不得通过延长单次会话补足。
