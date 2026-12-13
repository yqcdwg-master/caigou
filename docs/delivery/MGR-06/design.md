# MGR-06 经理手册交付效率优化 技术方案

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 3 |
| Spec | MGR |
| 阶段 | 技术设计（design） |
| 角色 | TL（受开发经理管理） |
| 状态 | 待用户 `确认技术方案`（Revision 3；Revision 2 的审批已因本次改动失效） |
| 日期 | 2026-12-13 |
| 依据需求 | [`requirements.md`](requirements.md)（Revision 2，用户已 `确认需求`，SHA-256 `2ed550824ecf2a4b06e724c77ac7089764384c65415af46ee577729f4e62f7ba`） |
| 依据审查 | [`code-review.md`](code-review.md)（Revision 2 复审，结论 `CHANGES_REQUESTED`，发现 N1～N4） |
| 目标产物 | [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) v1.2（累计 v1.1 + v1.2） |

> 本轮只修订本设计文件，不修改手册、需求、实现、审查、测试、发布、`manifest.toml`、`approvals.toml`、
> 任务契约、workflow 或 bridge 代码，也不执行 Git 写操作、PR 操作或部署。待用户重新 `确认技术方案`
> 后，才允许分派 Dev 返工手册。

## 0. 修订记录

| Revision | 日期 | 变更摘要 | 审批状态 |
| --- | --- | --- | --- |
| 1 | 2026-12-13 | 初始技术方案（F1～F8 前） | 用户已确认；已因 Revision 2 失效 |
| 2 | 2026-12-13 | 两阶段 checks、Ready 责任人、交付范围 | 用户已确认；已因 Revision 3 失效 |
| 3 | 2026-12-13 | 按复审 N1～N4 重写 release 门禁时序：审批前禁止 `run-release-check`，改用独立的本地 `delivery-gate` 诊断；定义 `quality_gates.delivery_gate` 的无循环证据链；修正快速路径顺序；统一“预期未就绪失败”枚举 | 待用户 `确认技术方案` |

## 1. 方案结论

继续采用“单文件、定点修改、不重构”的方案，在 Revision 2 基础上只修 release 门禁时序与相关口径：

1. 只修改 `docs/development/MANAGER_PLAYBOOK.md`；`AGENTS.md`、`docs/delivery/README.md`、任务模板、
   workflow 和 bridge 均不改。手册版本仍为 v1.2（v1.2 尚未合并、没有外部读者，本次返工在 v1.2 内修正，不升 v1.3）。
2. 请求 `requirements`/`design`/`release` 审批前，精确 head 上只需要三个代码 checks
   （`backend`、`frontend`、`agent-bridge`）为 `SUCCESS`，`delivery-gate` 只允许是**预期未就绪失败**。
   审批前**禁止运行 `run-release-check`**，也不得声称它已通过；如确需本地预检，只运行只读的
   `delivery-gate` 本地诊断，并按“每个失败项都属于预期未就绪集合”判定，而不是要求它返回通过。
3. 用户 `批准上线` 后，经理在 `H1` 上记录 release 事件、`manifest.head_sha = H1`、状态
   `RELEASE_APPROVED`，并在同一份 `manifest.toml` 中按证据链置 `quality_gates`；`publish-stage`
   提交这两个元数据文件形成 `H2`。`quality_gates.delivery_gate = passed` 是经理对“`H2` 静态条件成立”
   的声明，不是 `run-release-check` 的输出；其正确性由 `H2` 上的 `delivery-gate` CI 与 Ready 后的
   `run-release-check` 两次独立执行验证。
4. `H2` 推送后、合并前的固定顺序是：
   `H2` → 四个必需 checks 全绿 → 经理标记 Ready → `run-release-check` → `merge-delivery`。
   `run-release-check` 只用于合并前，不作为任何审批请求的前置条件。
5. `§3.3` 明确 Dev 只维护实现提交与 PR 标题/正文，Draft→Ready 只由经理在 `H2` 四 checks 全绿后执行；
   `§7.3` 快速路径补上“标记 Ready”。

本方案不放宽三个审批点、审批哈希/`H1 -> H2` 绑定、分支保护、四个必需 checks、dry-run 或安全要求。

## 2. 复审发现与处置（N1～N4）

| 编号 | 严重度 | 复审发现 | 本设计的处置 |
| --- | --- | --- | --- |
| N1 | 阻断 | §4.1 第一阶段要求请求 `release` 审批前运行 `run-release-check`；该命令要求 manifest 已 `RELEASE_APPROVED`、release 事件已批准、`quality_gates` 全 `passed`、PR 非 Draft、四个 checks 全绿，审批前不可能通过 | 审批前删除 `run-release-check`；改为只读的 `delivery-gate` 本地诊断，只校验失败项类别；`run-release-check` 仅出现在“四 checks 全绿 → 标记 Ready”之后、合并之前；见 §4.3、§4.4 |
| N2 | 高 | §7.3 快速路径写成 `H2 → 四 checks → run-release-check → merge`，漏掉“标记 Ready”，而 `run-release-check` 要求 PR 非 Draft | 快速路径改为 `H2 → 四 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery`；见 §4.3、§5 |
| N3 | 中/高 | “预期未就绪失败”只写 `quality_gates` 为 `pending`，未覆盖返工时常见的 `code_review=failed` | 统一为“`quality_gates` 尚未全部 `passed`”，并明确它只在当前精确 head 已有对应角色通过结论或门禁尚未评估时成立；哈希不匹配、脚本异常、契约解析失败、分支/PR 形状错误、基础设施失败仍是真实失败；见 §4.5 |
| N4 | 低 | §3.3 “PR 状态维护归 Dev”与“经理独占 Ready 转换”存在字面歧义 | §3.3 改为“实现提交、PR 标题/正文维护归 Dev；Draft→Ready 只由经理在 §5.6 规定时点执行”；见 §4.10、§5 |

复审同时指出 `design.md` §4.2 中“以本地 `run-release-check` 置 `quality_gates`”与 N1 同源。本 Revision 3
已将 §4.4 整体重写，不再让 `quality_gates` 依赖 `run-release-check`。

## 3. 目标结构（v1.2 返工后）

保持 v1.1/v1.2 的章节骨架，避免读者重新学习手册；只调整下列章节。

| 章节 | 处置 | 说明 |
| --- | --- | --- |
| 文档头表 | 保留 | 版本保持 v1.2；生效日期不变 |
| §1 目的与效力、§1.1 效率原则 | 保留 | 上限表与例外记录规则不动 |
| §2 角色与边界、§2.1 | 保留 | 不新增角色；Ready 转换写入手册流程，不改角色产物职责 |
| §3.1 任务编号与拆分 | 保留 | 五项拆分触发与上限不动 |
| §3.2 任务契约 | 保留 | `timeout_seconds` 区间已在 Revision 2 设计；本次不再改 |
| §3.3 分支与交付 | 调整 | 按 N4 区分“PR 标题/正文维护归 Dev”与“Draft→Ready 只由经理执行” |
| §4 三个审批点 | 保留 | 审批点、哈希/`H1 -> H2` 绑定不变 |
| §4.1 审批前置条件 | 调整 | 删除审批前 `run-release-check`；补本地 `delivery-gate` 诊断与预期失败枚举；明确 `run-release-check` 仅合并前 |
| §4.2 审批申请包 | 微调 | 第 4 项补“不得声称 `delivery-gate` 已 `SUCCESS` 或 `run-release-check` 已通过” |
| §5.0 通用执行节奏 | 保留 | 80%、同 revision 续作、两次无效停止不动 |
| §5.1 阶段 0 | 保留 | 创建分支与 Draft PR 骨架；此时不得标记 Ready |
| §5.2 PM 需求、§5.3 TL 方案 | 保留 | 已只引用 §4.1，无需重复 |
| §5.4 Dev 实现 | 保留 | 更新既有 Draft PR；等待三个代码 checks；预期 `delivery-gate` 失败不阻断 |
| §5.5 TL 审查 | 保留 | `PASS` 与进入 QA 的条件为三个代码 checks 全绿 + 预期未就绪失败 |
| §5.6 QA 与发布准备 | 调整 | 请求审批前用本地 `delivery-gate` 诊断；批准后按 §4.4 置 `quality_gates` 并形成 `H2`；四 checks → Ready → `run-release-check` → 合并 |
| §5.7 合并与收尾 | 调整 | 明确“Ready 在四 checks 之后、`run-release-check` 之前”的唯一顺序 |
| §6.1～§6.4 | 保留 | 预检与 bridge 规范不动 |
| §6.5 工具异常快速恢复 | 保留 | 四行“禁止/允许/记录”表不动 |
| §7 分支保护与合并 | 调整 | §7.2 补“`run-release-check` 仅合并前”；§7.3 修正快速路径（N2） |
| §8～§12 | 保留 | 状态机、审批记录、安全不动 |
| §13 本轮授权边界 | 保留 | “已审批且已标记 Ready 的 PR”不变 |
| §14 落地检查清单 | 微调 | 增加 N1～N4 的勾选项 |
| 附录 A/B | 保留 | 命令与入口不动 |
| 附录 C | 保留 | Revision 2 的来源口径不再改 |

## 4. 关键规则设计

### 4.1 任务切片（AC-01）

保留 v1.2 现有规则，不新增数值：

- 单任务上限：1.5 人日、20 个变更文件、12 条 AC、1 个可独立验收的垂直切片。
- 单员工 job：30 分钟目标、45 分钟预警、超过 60 分钟必须在契约或交付记录说明不能拆分的原因。
- 拆分触发（任一命中即拆）：预计超上限、同时触及 3 个以上子系统、包含两个以上可独立验收能力、
  迁移/后端 API/前端页面/大规模回归中任一部分可独立交付、无法在一个审批周期闭环。
- 拆分必须在创建任务契约前完成，禁止“先开工再补拆”；拆分证据写入 `tasks.md` 与契约。
- 拆分后一任务一分支一 PR 一交付目录，禁止共用。

### 4.2 两阶段 checks 口径（AC-02）

审批前置分成两个明确时点：

| 阶段 | 时点 | 精确 head 上必须满足 |
| --- | --- | --- |
| 第一阶段：请求审批 | 请求 `requirements`/`design`/`release` 任一 gate 的用户确认前 | `backend`、`frontend`、`agent-bridge` 三个代码 checks 为 `SUCCESS`；`delivery-gate` 只允许是**预期未就绪失败**；无 pending、无其他失败、无等待重跑、无已知 flaky；产物 SHA-256 已固定；经理已独立验证 |
| 第二阶段：合并前 | 用户批准 `release` 并形成 `H2` 后 | `H2` 上四个必需 checks（`backend`、`frontend`、`agent-bridge`、`delivery-gate`）全部 `SUCCESS`；任一未通过即禁止合并 |

为什么不能把四个必需 checks 全绿作为请求审批的前置条件：

- `backend`、`frontend`、`agent-bridge` 工作流在 `pull_request` 与 `push main` 触发，阶段 0 创建的 Draft PR
  已提供精确 head 的运行载体。
- `delivery-gate` 要求 `manifest.status` 属于 `RELEASE_APPROVED`/`MERGED`、三个 gate 已批准、
  `quality_gates` 全 `passed` 且材料齐全（[`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py)
  的 `RELEASE_READY_STATUSES`、`QUALITY_GATE_NAMES` 与 `REQUIRED_MATERIALS` 校验），而 `release` 审批
  正是用户在看到申请后才作出。请求审批前它不可能 `SUCCESS`。
- 因此 `release` 审批绑定的是 `H1` 上“三个代码 checks 全绿 + `delivery-gate` 预期未就绪失败”，
  `H2` 才是四 checks 全绿的时点。

### 4.3 四时点 release 时序（逐命令可执行）

以下四个时点是本设计的核心。每个前置条件都标明证据来源；箭头只向一个方向，不存在回边。

#### T0 请求 `release` 审批前（head = `H1` 候选，PR 仍 Draft）

必须同时满足：

1. `git rev-parse HEAD` 得到的精确 head 与 Draft PR 的 `headRefOid` 一致；PR 为 Draft
   （`gh pr view <PR> --json headRefOid,isDraft,statusCheckRollup`）。
2. 该 head 上 `backend`、`frontend`、`agent-bridge` 三个 checks 为 `SUCCESS`；`delivery-gate` 为
   `FAILURE`，且其每个失败项都属于 §4.5 的“预期未就绪”集合。
3. `test-report.md`、`release.md` 已由 QA 写完并落盘，审批将绑定的产物 SHA-256 已计算。
4. 经理已独立运行关键测试，并核对测试报告、PR head、CI run 和 commit 一致。
5. 如需本地预检，只运行只读的 `delivery-gate` 本地诊断（与 CI 调用同一 `validate_delivery`）：

```bash
backend/.venv/bin/python tools/agent_bridge/bridge.py delivery-gate <TASK-ID> \
  --head-sha <H1> --json
```

该命令在审批前**预期以非零退出并输出失败项**。判定标准不是“退出码为 0”，而是“每一行 FAIL 都可归入
§4.5 的预期集合”。`delivery-status <TASK-ID> --json` 可用于核对三个 gate 与 manifest 状态。

本时点禁止：

- 运行 `run-release-check`：它在审批前必然因 manifest 未 `RELEASE_APPROVED`、缺少 release 事件、
  `quality_gates` 未全 `passed`、PR 为 Draft、四个 checks 未全绿而失败；把它当审批前置会形成循环。
- 声称 `delivery-gate` 已 `SUCCESS` 或 `run-release-check` 已通过。
- 标记 Ready、写入 `release` approved 事件或修改 `approvals.toml`。

#### T1 用户批准后、推送 `H2` 前（head = `H1`，PR 仍 Draft）

1. 用户明确说出 `批准上线`；按 §4 规则记录用户原话。
2. 计算 `test-report.md`、`release.md` 的 SHA-256；记录 `H1 = git rev-parse HEAD`。
3. 追加 `release` approved 事件：`artifacts = ["test-report.md", "release.md"]`、
   对应哈希、`commit_sha = H1`；`record_approval` 会把 `manifest.head_sha` 写为 `H1`、状态写为
   `RELEASE_APPROVED`。
4. 在同一份未提交的 `manifest.toml` 中按 §4.4 的证据链写入 `quality_gates`：
   `code_review = "passed"`、`tests = "passed"`、`delivery_gate = "passed"`。
5. 推送前核对工作区改动只有 `approvals.toml` 与 `manifest.toml`（`git status --porcelain`）。
6. 运行 `publish-stage` 提交这两个文件，形成 `H2`。
7. 推送后核对：`git rev-parse <H2>^` 等于 `H1`；`git diff --name-only <H1>..<H2>` 只包含
   `docs/delivery/<TASK-ID>/approvals.toml` 与 `docs/delivery/<TASK-ID>/manifest.toml`，即
   `delivery_docs.release_binding_valid(H1, H2)` 成立。

本时点禁止：

- 运行 `run-release-check`（`H2` 的 checks 尚未产生，运行必失败，且它要求 PR 非 Draft）。
- 夹带任何代码、测试、报告、发布清单或无关文件；一旦夹带，`H2` 不再是合法元数据提交，审批失效。
- 在 T1 之前把 `quality_gates` 置为 `passed` 以“提前”让 `delivery-gate` 变绿。

#### T2 推送 `H2` 后、四个 checks 全绿前（head = `H2`，PR 仍 Draft）

1. 等待 `H2` 上 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 四个必需 checks 全部 `SUCCESS`。
2. 此时 PR 仍为 Draft，因为 `delivery-gate` 工作流只读 `validate_delivery`，不检查 Draft 状态；
   四 checks 可以在 Draft 上全绿。
3. 若任一 check 失败（含 `delivery-gate` 的真实失败），禁止标记 Ready、禁止合并；按审批失效规则
   回到返工并重新测试、重新 `批准上线`。

本时点禁止：

- 标记 Ready（必须等四 checks 全绿之后）。
- 运行 `run-release-check`（PR 仍 Draft，必然 `pr_not_draft` 失败）。
- 用 rerun 掩盖可修复的失败；基础设施故障需记录后重跑。

#### T3 四个 checks 全绿后、合并前（head = `H2`，PR Draft→Ready）

固定顺序，不得交换：

1. 经理把 Draft PR 标记 Ready。该动作只改变 PR 状态，不产生 commit，不改变 `H2` head，不扩大审批范围。
2. 运行 `run-release-check <TASK-ID>`。此时四项条件才同时成立：manifest 已 `RELEASE_APPROVED`、
   release 事件已批准且哈希匹配、`quality_gates` 全 `passed`、PR 非 Draft、四个 checks 全绿；
   该命令还会逐条执行契约 `verification`。
3. `run-release-check` 通过后运行 `merge-delivery <TASK-ID> --message ...`；它内部再次复用
   `validate_delivery`，并要求 PR 非 Draft、PR head 等于本地 HEAD、四个必需 checks 通过。

本时点禁止：

- 在 Ready 之前运行 `run-release-check` 或合并。
- Ready 之后推送任何 commit；任何文件变化都会使 `H2` head 前移、审批与 checks 失效。
- 跳过 `run-release-check` 直接合并。

一句话顺序（同时写入 §5.6、§5.7、§7.3）：

```text
H2 → 四个必需 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery
```

### 4.4 `quality_gates` 的证据链与无循环论证

`H2` 上的 `delivery-gate` CI 会读取 `quality_gates`，因此 `H2` 的 `manifest.toml` 必须三项均为 `passed`。
问题是如何在不运行 `run-release-check` 的前提下如实置位。本设计的口径：

| 字段 | 证据来源（在 T1 记录，早于 `H2` 推送） |
| --- | --- |
| `quality_gates.code_review = passed` | `H1` 上 [`code-review.md`](code-review.md) 结论为 `PASS`；经理已核对文件内容、精确 head 与 CI |
| `quality_gates.tests = passed` | `H1` 上 `test-report.md` 记录的 QA 自动化/回归结果；经理已独立运行关键测试并核对 commit |
| `quality_gates.delivery_gate = passed` | 经理对以下**静态事实**的声明：manifest 状态为 `RELEASE_APPROVED` 且 `head_sha = H1`；七份必需材料齐全且非空；`requirements`/`design` 已批准且哈希匹配；`release` 已批准、`test-report.md`/`release.md` 哈希匹配且 `commit_sha = H1`；`required_checks` 为四项、`release_mode = dry-run`、`branch`/`base_branch` 正确。推送前核对工作区只有两个元数据文件，推送后核对 `H2^ = H1` 且 `H1..H2` 只改这两个文件 |

关键区别：

- `quality_gates.delivery_gate` 是**门禁的输入声明**，不是门禁的**输出结果**。它由经理依据上表静态事实写入，
  不依赖任何 check 已通过。
- 该声明是否真实，由两次**独立**执行验证：`H2` 上的 `delivery-gate` CI（`validate_delivery`）和 Ready 后的
  `run-release-check`。若声明不实，`H2` 的 `delivery-gate` 会失败，四 checks 不绿，无法 Ready、无法合并。
- 因此不存在循环依赖：审批请求要求 `H1` 三代码 checks；`H2` 要求审批；四 checks 要求 `H2`；Ready
  要求四 checks；`run-release-check` 要求 Ready 与四 checks；合并在最后。没有任何一步要求它后面的步骤先完成。

依赖关系（单向）：

```text
H1 三代码 checks + 预期失败
  → 用户批准（绑定 H1）
  → 记录 release 事件 + quality_gates + publish-stage
  → H2
  → H2 四 checks 全绿
  → 经理标记 Ready
  → run-release-check
  → merge-delivery
```

明确禁止：

- 用 `run-release-check` 的结果反推 `quality_gates`（审批前它根本不能通过）。
- 为了让 `H2` 变绿而虚构 `quality_gates`；`delivery-gate` 的哈希、材料、绑定校验仍独立生效。
- 把 `quality_gates.delivery_gate = passed` 解释为“`run-release-check` 已通过”。

### 4.5 “预期未就绪失败”的统一口径（N3）

`delivery-gate` 的失败项只有在**仅因尚未到 release-ready** 时才属于预期未就绪：

1. `manifest:status` 尚未到 `RELEASE_APPROVED`/`MERGED`。
2. `quality_gates` **尚未全部 `passed`**，包括：
   - 仍为 `pending`（该质量门禁尚未评估）；
   - 因上一轮审查或测试结论而为 `failed`，但当前精确 head 上已有对应角色的通过结论
     （`code_review` 对应 TL `PASS`，`tests` 对应 QA 结果）。若当前 head 没有该通过结论，
     则按真实失败处理，不得归入预期。
3. 必需材料尚未产出（缺失或为空）。
4. 前序 gate 尚未批准，或 `release` 事件尚未记录（`gate:release` / `release:commit` 缺失）。

以下任何情况都不是预期未就绪失败，必须视为真实失败并阻断审批或合并：

- 契约缺失、多于一个、TOML 解析失败或 `task_id` 不匹配。
- `manifest.toml`/`approvals.toml` 缺失、为空或解析失败。
- `branch`/`base_branch` 与 `task/<TASK-ID>`/`main` 不一致，`release_mode` 不是 `dry-run`，
  `required_checks` 不是四个必需 checks。
- 任一审批绑定产物哈希不匹配、产物缺失。
- `release` 事件的 `commit_sha` 与 `manifest.head_sha` 不一致，或 `H1 -> H2` 绑定不成立。
- 脚本异常、超时、权限错误、网络或基础设施失败。
- `run-release-check` 中的 PR 形状、`pr_head`、`pr_not_draft`、`required_checks` 或契约 `verification` 失败。

不得把“预期未就绪失败”扩大为任意 `delivery-gate` 错误，也不得用它放行真实失败。

### 4.6 Draft PR 的 Ready 转换（AC-02）

- 唯一时点：`H2` 上四个必需 checks 全部 `SUCCESS` 之后、运行 `run-release-check` 之前。
- 唯一责任人：经理。
- 动作边界：只把 PR 从 Draft 改为 Ready，不产生 commit、不修改文件、不改变 `H2` head、
  不扩大审批范围，也不替代任何 checks。`run-release-check` 与 `merge-delivery` 都要求 PR 非 Draft。
- 禁止时点：阶段 0 创建骨架时、Dev 实现与返工期间、TL 审查期间、QA 测试期间、`H2` 四 checks 全绿之前，
  任何角色（含经理、Dev）不得标记 Ready。
- 标记 Ready 后不得再推送任何 commit；若有代码、测试、报告、发布清单或元数据变化，审批按失效规则处理，
  必须先重新审查、测试和 `批准上线`，再重新走
  `H2 → 四 checks → Ready → run-release-check → merge`。

### 4.7 审批申请包（AC-03）

保留六项固定内容、12 行上限、5 分钟时效与全角色 80% 收口；第 3、4 项强调不得提前声称通过：

1. `TASK-ID`、当前 revision 和审批 gate。
2. 绑定产物名与 SHA-256 前 12 位；三个 gate 均附精确 head 短 SHA；`release` 另附 `H1` 短 SHA。
3. `git diff --stat` 摘要与 AC 覆盖结论；`release` gate 必须注明“审批覆盖 PR 完整 diff，同时包含
   v1.1 与 v1.2，`main` 尚无 v1.1 基线”。
4. 实际执行的测试/迁移/CI 结果：三个 gate 均列出三个代码 checks 为 `SUCCESS` 与 `delivery-gate` 的
   预期未就绪状态；`release` gate 另注明“合并前 `H2` 四 checks 全绿”的判定条件。**不得**声称
   `delivery-gate` 已 `SUCCESS`，也不得声称 `run-release-check` 已在审批前通过。
5. 剩余风险、明确非目标和回滚方式。
6. 一句明确的请求（如“如同意请回复 `确认技术方案`”）。

时效与收口：适用 checks 转绿后 5 分钟内发出；员工在预计用时 80% 前停止扩展实现或测试，
最后 20% 用于写报告、核对 diff 和整理证据。

### 4.8 预算收口、续作与停止（AC-04）

沿用 v1.2 的集中定义，不改变内容：80% 收口、同一 revision 续作（记录“续作原因”和
“上一会话完成到哪一步”）、revision 提升条件、同一失败现象连续两次修复无效即停止盲试。

### 4.9 bridge 预检与收尾恢复（AC-05）

沿用 v1.2 的四行表，每行必须有“禁止 / 允许 / 记录”：

| 现象 | 禁止 | 允许 | 记录 |
| --- | --- | --- | --- |
| `verification` 含 `!`、复杂管道或重定向 | 换普通 shell 绕过门禁、把失败解释为环境问题 | 改写为 argv/`&&`/`cd`；否定断言用 `python3 -c` 或 `test`；重新预检 | 失败命令与改写后命令 |
| `merge-delivery` 返回非零 | 直接重试 merge、改写本地 `main` | 先 `gh pr view` 与 `git fetch origin`；PR 已 `MERGED` 只补 bridge/manifest 记录；仍 `OPEN` 才排查门禁或网络 | `merge_reconciliation` |
| `git ls-remote` 或远端分支删除超时 | 反复重试同一网络命令、跳过远端清理 | 用 `gh api` 读取/删除 `git/ref/heads/task/<TASK-ID>` | `remote_method` |
| `cleanup-delivery` 后状态读取异常 | 清理后继续运行 `delivery-status`、让 bridge 补建占位文档 | `cleanup-delivery` 作为最后一步；审计使用清理前快照与 `.agent-bridge/deliveries/<TASK-ID>/delivery.json`；单独修复 bridge | 清理前快照与异常现象 |

### 4.10 角色表述（N4）

将 §3.3 改为：

> 阶段 0 由经理创建分支与 Draft PR 骨架并保持 Draft。实现提交、PR 标题/正文维护归 Dev；
> Draft→Ready 状态转换只由经理在 `H2` 上四个必需 checks 全绿后执行，该动作只改 PR 状态、
> 不产生 commit、不扩大审批范围；其他时点任何角色不得标记 Ready。

§5.4 第 5 步保持“PR 保持 Draft，不得自行标记 Ready、merge 或推送 `main`”，与 §3.3 对齐。

### 4.11 时效复盘与不虚构（AC-06）

- 附录 C 保留九项实测数据：13 个 bridge job、约 118 分钟、约 73 文件/13,533 行、
  Dev 59.7/QA 31.5/TL 23.9/PM 2.9 分钟、1 次并发缺陷返工、2 次前端 CI 失败、6 个 QA job、
  1 次 `release` 审批失效、约 8 小时 54 分等待；不得删除或美化。
- 来源口径保持 Revision 2：v1.1 附录记录（提交 `aef9176`）与
  [`SPEC-03-01/test-report.md`](../SPEC-03-01/test-report.md) revision 13；`delivery.json` 在本 worktree
  不可读，未现场复核逐 job 时长。
- 不得声称已执行真实生产部署、生产迁移、DNS/证书变更或客户通知；`release_mode` 固定 `dry-run`；
  真实 CI、分支保护和 PR 仍标注为“待经理在真实仓库执行”。

### 4.12 实际交付范围与审批覆盖

- MGR-06 的**实际交付范围**是 v1.1 与 v1.2 的累计手册变化，不是仅 v1.2 的定点修改。
- `main` 当前仍是 v1.0；v1.1 提交 `aef9176` 不是 `main` 的祖先。PR diff、以及 `release` 审批绑定的
  代码提交 `H1`，覆盖 v1.1 与 v1.2 的全部手册改动。
- `release` 审批覆盖 PR 完整 diff；审批申请包、PR 正文和 `release.md` 必须明确写出“`main` 尚无 v1.1
  基线、本 PR 同时交付 v1.1 与 v1.2”，不得让读者误以为只批准了 v1.2 的定点修改。
- 若后续改为先合并 v1.1、再单独交付 v1.2，实际交付范围与 `H1` 覆盖面随之变化，必须重新确认需求与审批。

## 5. 逐节修改清单（最小变更）

实现或返工任务只允许修改 `docs/development/MANAGER_PLAYBOOK.md`（返工任务另允许其
`docs/delivery/MGR-06/implementation.md`）。本轮设计不执行这些修改。

| 位置 | 动作 | 目标内容 |
| --- | --- | --- |
| §3.3 | 调整 | 按 §4.10：Dev 维护实现提交与 PR 标题/正文；Draft→Ready 只由经理在 `H2` 四 checks 全绿后执行 |
| §4.1 第一阶段表格 | 调整 | 删除“`release` gate 另运行 `run-release-check`”；改为“如需本地预检，运行只读 `delivery-gate` 诊断并核对失败类别”；明确 `run-release-check` 仅用于合并前 |
| §4.1 预期失败定义 | 调整 | 按 §4.5 改为“`quality_gates` 尚未全部 `passed`”，并保留真实失败清单 |
| §4.1 阶段语义段 | 调整 | 明确 `delivery-gate` 在审批前必然未就绪；`run-release-check` 在 `H2` 四 checks 全绿并标记 Ready 后才可运行 |
| §4.2 第 4 项 | 微调 | 补“不得声称 `delivery-gate` 已 `SUCCESS` 或 `run-release-check` 已通过” |
| §5.6 第 6 步 | 调整 | 请求审批前：`H1` 三代码 checks `SUCCESS`、`delivery-gate` 预期未就绪失败；需要预检时用 `delivery-gate` 本地诊断；禁止运行 `run-release-check` |
| §5.6 第 7 步 | 保留 | 发布申请包写明实际交付范围与审批覆盖（v1.1+v1.2） |
| §5.6 第 8 步 | 调整 | 用户批准后：记录 `H1`、置 `RELEASE_APPROVED`、按 §4.4 置 `quality_gates`、`publish-stage` 形成 `H2`；核对 `H2^ == H1` 且只改两个元数据文件 |
| §5.6 第 9 步 | 调整 | `H2` 四 checks 全绿 → 经理标记 Ready → `run-release-check` → 合并；任一 check 失败重新审批 |
| §5.7 合并前检查 | 调整 | 明确顺序：PR 已在四 checks 全绿后标记 Ready，然后 `run-release-check` 通过，最后 `merge-delivery` |
| §7.2 | 微调 | “合并前必须运行 `run-release-check`”改为“四 checks 全绿并标记 Ready 后、合并前运行”；明确审批前不运行 |
| §7.3 快速路径 | 调整 | 按 N2 改为 `publish-stage 生成 H2 → 四个 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery` |
| §10 验收清单 | 调整 | 增加：审批前不得运行或声称 `run-release-check`；`quality_gates` 尚未全部 `passed` 在审批前不算验收失败；Ready 顺序唯一 |
| §14 | 微调 | 增加 N1～N4 的关闭勾选项（审批前无 `run-release-check`、快速路径含 Ready、预期失败覆盖非 `passed`、角色表述无歧义） |
| 附录 C | 保留 | 九项数据与来源口径不动 |

明确不改：`AGENTS.md`、`docs/delivery/README.md`、`docs/tasks/`、`docs/specs/`、`.github/`、
`tools/agent_bridge/`、`backend/`、`frontend/`、`manifest.toml`、`approvals.toml`。

## 6. AC 映射

### AC-01 Spec 必须拆分为可独立验收的任务切片

- 落地：§1.1 效率原则表、§3.1 拆分触发与例外（均保留）。
- 判定：1.5 人日/20 文件/12 AC、30/45/60 分钟、五项拆分触发、“一任务一分支一 PR 一交付目录”、
  禁止先开工后补拆同时存在。
- 验证：关键词检查 + 人工逐条核对。
- 结论：可满足，本次不修改。

### AC-02 请求审批前必须完成精确 head 的 CI 与证据检查（两阶段口径）

- 落地：§4.1（两阶段表）、§4.2 第 4 项、§4.3（四时点）、§4.4（`quality_gates` 证据链）、
  §4.5（预期失败枚举）、§4.6（Ready）、§5.1、§5.4、§5.5、§5.6、§5.7、§7.3、§10、§13。
- 可执行性证明（逐项对应 AC-02 的三段要求）：
  1. **请求 `requirements`/`design`/`release` 审批前**：T0 只要求三个代码 checks `SUCCESS`；
     `delivery-gate` 的每个失败项必须落在 §4.5 预期集合；审批前禁止运行 `run-release-check`，
     本地预检用只读 `delivery-gate` 诊断。
  2. **用户批准 `release` 并形成 `H2` 后、合并前**：T2 要求 `H2` 上四个必需 checks 全 `SUCCESS`；
     T3 才标记 Ready、运行 `run-release-check`、合并。
  3. **Ready 唯一时点与责任人**：`H2` 四 checks 全绿后、`run-release-check` 之前，仅经理执行；
     不产生 commit，不扩大审批范围。
- 判定证据：手册同时出现“审批前三代码 checks + 预期未就绪失败”“审批前禁止 `run-release-check`”
  “`H2` 四 checks 全绿 → 标记 Ready → `run-release-check` → `merge-delivery`”；保留 SPEC-03 的
  2 次前端 CI 失败与 1 次 `release` 审批失效反例。
- 结论：可满足；Revision 2 的 N1 循环依赖已由 T0 删除 `run-release-check` 消除。

### AC-03 审批申请包必须在 CI 转绿后按固定结构及时发出

- 落地：§4.7（六项、12 行、5 分钟、80%）。
- 判定：六项固定内容与 12 行同时存在；release 申请包列出三个代码 checks 与 `delivery-gate` 预期状态，
  注明合并前 `H2` 四 checks 全绿条件，并写明实际交付范围（v1.1+v1.2）；不得预先声称
  `delivery-gate` 或 `run-release-check` 已通过。
- 验证：关键词“12 行”“5 分钟”“80%”“SHA-256 前 12 位”存在；人工核对第 3、4 项。
- 结论：可满足。

### AC-04 同一 revision 续作与失败停止条件必须可执行

- 落地：§3.2、§5.0、§6.3、§11（均保留）。
- 判定：同 revision 续作、revision 提升、两次无效停止三条同时存在且互不矛盾。
- 验证：关键词“同一 revision”“续作原因”“上一会话完成到哪一步”“连续两次修复无效”存在。
- 结论：可满足，本次不修改。

### AC-05 bridge 预检与收尾异常必须有标准恢复路径

- 落地：§3.2、§5.7、§6.1、§6.5、§11（均保留）。
- 判定：四类异常各有禁止动作与允许动作；无“重试 merge”或“清理后继续查状态”的许可。
- 验证：关键词“预检”“merge_reconciliation”“remote_method”“cleanup-delivery”“最后一步”存在。
- 结论：可满足，本次不修改。

### AC-06 时效复盘依据必须完整且不得虚构

- 落地：附录 C、§7.2、§8/§13、§14。
- 判定：九项数据齐全；来源口径明确为 v1.1 附录记录 + 测试报告 revision 13，写明未现场复核；
  无肯定性部署表述；`release_mode = dry-run`。
- 验证：数据关键词检查 + 否定表述扫描 + 人工核对。
- 结论：可满足。

## 7. 验证设计

### 7.1 本设计任务的验证（实际执行）

本 Revision 3 只修改 `docs/delivery/MGR-06/design.md`，实际执行以下命令：

```bash
test -s docs/delivery/MGR-06/design.md
rg -n '^## ' docs/delivery/MGR-06/design.md
rg -n 'Revision 3|run-release-check|H1|H2|标记 Ready|四 checks|四个必需 checks' docs/delivery/MGR-06/design.md
rg -n 'quality_gates|delivery_gate|预期未就绪|尚未全部|passed' docs/delivery/MGR-06/design.md
rg -n 'N1|N2|N3|N4|循环依赖' docs/delivery/MGR-06/design.md
python3 -c 'import sys,pathlib,re; p=pathlib.Path("docs/delivery/MGR-06/design.md"); text=p.read_text(encoding="utf-8"); links=re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", text); bad=[l for l in links if not l.startswith(("http://","https://","mailto:")) and not (p.parent/l).resolve().exists()]; print("broken links:", bad); sys.exit(1 if bad else 0)'
git diff --check
```

判定：`test -s` 退出码 0；`rg '^## '` 输出全部二级标题；三组关键词 `rg` 均有命中；链接检查输出
`broken links: []` 且退出码 0；`git diff --check` 无输出。实际输出见交付报告，不在设计文档内伪造。

### 7.2 实现或返工任务应执行的验证

`verification` 必须是 bridge 可解析的非交互命令，按“静态 → 关键词/一致性 → 链接 → diff”排序：

```bash
test -s docs/development/MANAGER_PLAYBOOK.md
rg -n '^## (1|3|4|5|6|7|10|13|14)\.|^## 附录 C' docs/development/MANAGER_PLAYBOOK.md
rg -n '两阶段|三个代码 checks|预期未就绪失败' docs/development/MANAGER_PLAYBOOK.md
rg -n 'H2.*四个必需 checks|四个必需 checks.*SUCCESS' docs/development/MANAGER_PLAYBOOK.md
rg -n '标记 Ready|更新既有 Draft PR|不得重复创建' docs/development/MANAGER_PLAYBOOK.md
rg -n '不得.*run-release-check|审批前.*run-release-check|run-release-check.*合并前' docs/development/MANAGER_PLAYBOOK.md
rg -n 'quality_gates.*尚未全部|尚未全部.*passed|code_review.*failed' docs/development/MANAGER_PLAYBOOK.md
rg -n '1800|3600|无法拆分' docs/development/MANAGER_PLAYBOOK.md
rg -n 'v1\.1|v1\.2|完整 diff|审批覆盖' docs/development/MANAGER_PLAYBOOK.md
rg -n 'v1\.1 附录记录|revision 13|未现场复核|delivery\.json' docs/development/MANAGER_PLAYBOOK.md
python3 -c 'import sys,pathlib,re; p=pathlib.Path("docs/development/MANAGER_PLAYBOOK.md"); text=p.read_text(encoding="utf-8"); links=re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", text); bad=[l for l in links if not l.startswith(("http://","https://","mailto:")) and not (p.parent/l).resolve().exists()]; print("broken links:", bad); sys.exit(1 if bad else 0)'
python3 -c 'import sys,pathlib,re; lines=pathlib.Path("docs/development/MANAGER_PLAYBOOK.md").read_text(encoding="utf-8").splitlines(); hits=[(i+1,l) for i,l in enumerate(lines) if re.search("已上线|已部署生产|已通知客户", l)]; bad=[(i,l) for i,l in hits if not re.search("不得|禁止|不授权|未|没有", l)]; print("affirmative deployment claims:", bad); sys.exit(1 if bad else 0)'
git diff --check
git diff --stat
```

判定标准：

- 章节与关键词命令全部有输出。
- 链接检查输出 `broken links: []` 且退出码 0。
- 否定表述检查输出 `affirmative deployment claims: []` 且退出码 0。
- `git diff --check` 无输出。
- `git diff --stat` 只出现 `docs/development/MANAGER_PLAYBOOK.md`，返工任务另允许
  `docs/delivery/MGR-06/implementation.md`（由其契约声明）。

### 7.3 人工时序核对（必须由经理或 TL 完成）

逐项核对 T0～T3：

- T0：三个代码 checks 的证据来自 `gh pr view` 的 `statusCheckRollup`；`delivery-gate` 每个 FAIL 都能
  归入 §4.5 预期集合；无 pending、无 rerun、无真实失败。
- T1：`H1` 来自 `git rev-parse HEAD`；审批事件哈希来自 `shasum -a 256`；`quality_gates` 三项均有
  §4.4 的证据；`H2^ == H1`，`H1..H2` 只改两个元数据文件。
- T2：`H2` 上四个 checks 全绿；PR 仍 Draft。
- T3：顺序为“四 checks → Ready → `run-release-check` → `merge-delivery`”；Ready 后无新 commit。
- 全文不存在“审批前运行 `run-release-check`”或“四 checks 之前标记 Ready”。
- 预期失败枚举覆盖 `quality_gates` 尚未全部 `passed`，但不吞掉 §4.5 列出的真实错误。
- 不存在 A 要求 B、B 又要求 A 的依赖。

## 8. 回滚

- **合并前**：关闭 PR、删除 `task/<TASK-ID>` 分支即可；`main` 上的手册仍为 v1.0，
  其他任务和审批不受影响。
- **合并后**：按制度新建修复任务，通过 PR `git revert <merged_commit>` 恢复；不得直接推送 `main`、
  force push 或改写历史，也不得修改 MGR-06 已记录的审批历史。
- 回滚影响范围仅限文档规则；不涉及数据库、部署、CI 配置或安全控制。

## 9. 风险与残余风险

| 编号 | 风险 | 影响 | 缓解 |
| --- | --- | --- | --- |
| R1 | 两阶段口径依赖 `delivery-gate` 当前实现 | 若 bridge 改变 gate 条件，手册会过时 | §4.1 明确“改造 gate 必须同步更新手册”；不把预期失败扩大为任意错误 |
| R2 | 经理被理解为可提前标记 Ready | checks 未全绿时 PR 进入可合并状态，绕过门禁 | 唯一时点（`H2` 四 checks 全绿后）与唯一责任人（经理），Ready 不替代 checks |
| R3 | 文档型 PR 仍触发 backend/frontend 全量 CI | 审批前等待时间增加 | 属于既有门禁成本；拆小任务后单次改动小，CI 仍是必要证据 |
| R4 | 上限过紧，迁移演练或真实并发测试被误判超限 | 为拆分牺牲验证质量 | 保留“必要工作可超限但须记录原因”的例外，且不得常态化 |
| R5 | 同 revision 续作被滥用为无限返工 | 任务不收敛 | 同时保留 revision 提升条件与“两次无效停止” |
| R6 | bridge/收尾规则被误读为绕过门禁 | 合并或审计失真 | §6.5 明确禁止动作，只允许补记录、换通道、用快照审计 |
| R7 | 复盘数据被扩写为生产成效 | 对外表述失实 | 附录 C 固定数据与来源；否定表述检查；`release_mode = dry-run` |
| R8 | `delivery.json` 不可读，逐 job 时长无法现场复核 | 数据引用受限 | 只引用 v1.1 附录记录与测试报告 revision 13；精确时长待经理在可访问环境补证 |
| R9 | SPEC-03 的 flaky 风险仍在 | 下一任务仍可能 CI 失败 | 精确 head 全绿、80% 收口、两次无效停止只能降低概率，不能消除 |
| R10 | PR 同时包含 v1.1 与 v1.2，审批范围被误读 | 用户批准范围小于实际合并内容 | §4.12 与申请包、PR 正文、`release.md` 明确完整 diff 与审批覆盖 |
| R11 | 经理提前把 `quality_gates` 置为 `passed` 以让 `H2` 变绿 | 门禁表面通过但证据失真 | §4.4 要求依据 TL `PASS`、QA 结果与静态条件如实置位；`delivery-gate` 的哈希与材料校验仍独立生效；虚报会使四 checks 失败、无法合并 |
| R12 | 经理误在审批前运行 `run-release-check` 并因失败误判为阻塞 | 审批无法发出或流程回退 | §4.3/§4.5 明确审批前禁止运行，改用 `delivery-gate` 诊断；`run-release-check` 只在 Ready 后 |
| R13 | 本地 `delivery-gate` 诊断的失败类别靠人工判断 | 误把真实失败当预期失败 | §4.5 给出白名单与真实失败清单；审批申请须如实列出失败项；`H2` CI 会再次独立校验 |

## 10. 范围外

- 不修改三个用户审批点、审批哈希/`H1 -> H2` 绑定、分支保护、必需 checks 和测试要求。
- 不修改产品功能、接口、数据模型、前端页面、迁移、workflow、bridge 或任务模板。
- 不重新执行或改写 SPEC-03 已合并的审批历史。
- 不执行真实生产部署、生产迁移、DNS/证书变更或客户通知；`release_mode` 固定 `dry-run`。
- 不决定是否上线；上线判断仍由用户作出。
- 不在本任务内调整 1.5 人日/20 文件/12 AC/60 分钟等数值。

## 11. 依赖与需确认项

1. **release 门禁时序**：审批前只用三个代码 checks + `delivery-gate` 预期未就绪失败；审批前禁止
   `run-release-check`；`H2` 四 checks 全绿后依次 Ready、`run-release-check`、合并。需用户在本设计
   `确认技术方案` 时确认此口径。
2. **`quality_gates.delivery_gate` 证据链**：由经理依据静态条件声明，由 `H2` CI 与 Ready 后的本地检查
   两次独立验证；不作为 `run-release-check` 的输出。需用户确认该口径。
3. **Draft PR Ready 责任人**：唯一时点为 `H2` 四 checks 全绿后，唯一责任人为经理；该动作不产生 commit、
   不扩大审批范围。
4. **实际交付范围**：MGR-06 的 PR 同时交付 v1.1 与 v1.2，`release` 审批覆盖完整 diff；
   若用户希望拆分交付，需先合并 v1.1 并重新确认需求与审批。
5. **实现任务分配**：待用户重新 `确认技术方案` 后，由经理新建文档返工任务，`allowed_paths` 至少含
   `docs/development/MANAGER_PLAYBOOK.md` 与该任务实现报告；由 TL 复审、QA 核对链接与命令、
   经理执行合并与 dry-run。本轮设计不启动该任务。

## 12. 结论

Revision 3 消除了复审 N1 的 `run-release-check` 循环依赖：审批前改用只读 `delivery-gate` 诊断，
`run-release-check` 只出现在“`H2` 四 checks 全绿 → 经理标记 Ready”之后、合并之前；同时给出
`quality_gates.delivery_gate` 的静态证据链，使 `H2` 四 checks 可以合法变绿而不依赖它自己的结果。
N2 的快速路径已补 Ready，N3 的预期失败枚举已统一为“`quality_gates` 尚未全部 `passed`”，N4 的角色
表述已消除歧义。AC-01～AC-06 均可通过对手册的定点修改满足；不改变任何审批、分支或安全硬规则。

本轮只修改设计，待用户重新 `确认技术方案` 后，才允许 Dev 返工 `MANAGER_PLAYBOOK.md`。
