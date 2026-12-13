# MGR-06 经理手册 v1.2 代码审查报告（Revision 4 措辞修订，审查结论同 Revision 3）

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 4 |
| Spec | MGR |
| 阶段 | 代码审查（review） |
| 角色 | TL（受开发经理管理） |
| 精确审查 head | `783dbbc6ec2bce76a616b38f5b3168910922bfc1` |
| 复审对象 | Dev Revision 5（实现提交 `5d1519112921d69b9e91cbc8cf55c2e73377e982`） |
| diff 范围 | `git diff main...783dbbc` |
| Draft PR | #7（`task/MGR-06` → `main`） |
| 审查日期 | 2026-12-13 |
| 依据需求 | [`requirements.md`](requirements.md)（Revision 2，SHA-256 `2ed550824ecf2a4b06e724c77ac7089764384c65415af46ee577729f4e62f7ba`） |
| 依据设计 | [`design.md`](design.md)（Revision 3，SHA-256 `d38444292aa3f7c632e388ead8d3adb8da59697d28d89cbfae7ce3166b5c9363`） |
| 依据实现 | [`implementation.md`](implementation.md)（Revision 5） |
| 上一轮审查 | [`code-review.md`](code-review.md) Revision 2（结论为未通过，N1～N5） |

## 0. 修订记录

| Revision | 日期 | 变更摘要 |
| --- | --- | --- |
| 3 | 2026-12-13 | 复审 Dev Revision 5，给出 `PASS`，N1～N4 全部关闭；正文 §1～§9 为该次审查记录。 |
| 4 | 2026-12-13 | 仅修订措辞：把“上一轮审查”元数据行与 L2 发现中对历史审查结论的字面引用改为“未通过/未通过结论”，避免 QA 派遣门禁把历史回退结论误判为当前结论。**技术结论、精确 head、N1～N4 关闭证据、CI 核对与全部低严重度发现均不变**；未重新审查实现，未修改其他文件。 |

## 1. 审查结论

**结论：PASS**

Dev Revision 5 在 [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) 中关闭了上一轮复审 N1～N4：

- N1：审批前已删除 `run-release-check` 前置，改为只读 `delivery-gate` 诊断；唯一顺序为
  `H2 → 四个必需 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery`，无回边。
- N2：§7.3 快速路径已补“经理标记 Ready”，与 §5.6、§5.7 一致。
- N3：“预期未就绪失败”改为覆盖 `quality_gates` 尚未全部 `passed`，同时保留哈希不匹配、脚本异常、
  契约解析失败、分支/PR 形状错误、基础设施失败等真实失败清单。
- N4：§3.3 区分“Dev 维护实现提交与 PR 标题/正文”与“Draft→Ready 只由经理执行”。

AC-02 的两阶段口径与 release 时序可执行；`quality_gates.delivery_gate = passed` 被明确定义为经理依据静态证据链
写入的门禁**输入声明**，不是 `run-release-check` 的输出，消除了 N1 同源的循环论证。未发现新增循环依赖、
审批放宽、门禁弱化、角色越界或未授权改动。AC-01、AC-03～AC-06 的既有有效规则未被删除或弱化。

本轮仅有两处低严重度措辞问题（§5.4 第 2 步的“PR 状态维护”旧措辞、N3 判定中“当前 head 已有通过结论”
在 TL 审查阶段的时序滞后），不影响门禁行为，不构成阻断。另有一项证据限制：受契约工具白名单约束，
无法直接读取 `783dbbc` 的历史 check-runs，故以当前 PR head `3fed6ca` 的等价 CI 佐证（详见 §2、§8）。

## 2. 审查范围与精确 head

- 精确审查 head：`783dbbc6ec2bce76a616b38f5b3168910922bfc1`（经理阶段提交
  `chore(manager): record MGR-06 dev revision 5 continuations`，仅改 [`manifest.toml`](manifest.toml)）。
- Dev 实现提交：`5d1519112921d69b9e91cbc8cf55c2e73377e982`
  （`docs(manager): close MGR-06 release gate timing findings`），只改
  [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md)（+103/-29）与 [`implementation.md`](implementation.md)（+90）。
- 审查依据是 `git diff main...783dbbc` 的实际 diff，而不是 Dev 报告、摘要或 CI 结论。
- PR diff（8 个文件，2127 insertions / 56 deletions）：

```text
A docs/delivery/MGR-06/approvals.toml
A docs/delivery/MGR-06/code-review.md
A docs/delivery/MGR-06/design.md
A docs/delivery/MGR-06/implementation.md
A docs/delivery/MGR-06/manifest.toml
A docs/delivery/MGR-06/requirements.md
M docs/development/MANAGER_PLAYBOOK.md
A docs/tasks/MGR-06-playbook-efficiency.md
```

- `5d15191..783dbbc` 只改 `docs/delivery/MGR-06/manifest.toml`，属于经理编排元数据，不是 Dev 产出；
  `5d15191` 之后手册与实现报告无任何变化（`git diff --stat 5d15191..783dbbc -- MANAGER_PLAYBOOK.md implementation.md` 为空）。
- 路径边界：`main...783dbbc` 未触及 `backend/`、`frontend/`、`.github/`、`tools/agent_bridge/`、
  `docs/specs/`，Dev 只写了手册与实现报告。工作区中 `docs/delivery/MGR-06/manifest.toml`
  仍有未提交改动（`status=IN_REVIEW`、追加 bridge job ID），由经理维护，不计入 Dev 范围。
- 基线：`main` 上的手册仍是 v1.0，PR #7 的实际 diff 同时包含 v1.1 与 v1.2；§4.2 第 3 项与 §5.6 第 7 步
  已如实写明 `release` 审批覆盖完整 diff。

CI 状态说明：审查期间 PR head 已前移到 `3fed6caf402ba5abb0abff0567904786e15f5b82`
（经理提交 `chore(manager): add MGR-06 re-review contract`，仅改 `docs/tasks/MGR-06-playbook-efficiency.md`）。
契约工具白名单只允许 `gh pr view`/`gh pr checks`/`gh run view`，没有 `gh api`/`gh run list`，
因此无法直接列出 `783dbbc` 的历史 check-runs。`783dbbc..3fed6ca` 只多出任务契约文件，交付输入
（manifest、approvals、材料）完全相同，故以实际读取到的等价 head 结果佐证：

| Check | `3fed6ca` 状态 | 用时 | 说明 |
| --- | --- | --- | --- |
| `backend` | `SUCCESS` | 1m26s | run `49066214296` |
| `frontend` | `SUCCESS` | 1m2s | run `49066214299` |
| `agent-bridge` | `SUCCESS` | 16s | run `49066214295` |
| `delivery-gate` | `FAILURE` | 7s | run `49066214311`，预期未就绪失败，见下 |

`delivery-gate` 失败项（run `49066214311` 日志逐条核对）：

```text
manifest:status: status=IN_DEVELOPMENT
quality_gate:code_review: code_review=failed
quality_gate:tests: tests=pending
quality_gate:delivery_gate: delivery_gate=pending
material:test-report.md: 缺失
material:release.md: 缺失
gate:release: 缺少 release 事件
release:commit: 缺少 approved release 事件
```

上述失败逐项对应 §4.1 预期集合第 1～4 类：`manifest` 未到 release-ready、`quality_gates` 尚未全部 `passed`、
必需材料缺失、`release` 事件缺失。未出现哈希不匹配、契约解析失败、分支/PR 形状错误、脚本异常或基础设施失败等
真实失败。`code_review=failed` 属 N3 的“上一轮审查失败”情形，本轮 PASS 落入 `code-review.md` 后，
审批 head 上即满足“对应角色通过结论”条件（见 §3 N3、§6 L2）。

## 3. N1～N4 关闭判定

| 编号 | 判定 | 主要证据 |
| --- | --- | --- |
| N1 | CLOSED | §4.1 `:165`、`:191-203`；§4.2 第 4 项 `:226-229`；§5.6 第 6 步 `:389-394`；§7.2 `:574`；§10 `:660-661` |
| N2 | CLOSED | §7.3 `:591-592`；§5.6 第 9 步 `:407-410`；§5.7 `:416`、`:428-429` |
| N3 | CLOSED | §4.1 `:168-184`；§10 `:659-660` |
| N4 | CLOSED | §3.3 `:115-117`；§5.4 第 5 步 `:334`；§14 `:737` |

### N1 CLOSED：审批前不再运行或要求 `run-release-check`

- §4.1 第一阶段表格已删除“`release` gate 另运行 `run-release-check`”，改为“如需本地预检，只运行只读的
  `delivery-gate` 诊断并核对失败类别”（[`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) `:165`）。
- 新增段落明确：`run-release-check` 只用于合并前，要求 manifest `RELEASE_APPROVED`、`release` 事件已批准且
  哈希匹配、`quality_gates` 全 `passed`、PR 非 Draft、四 checks 全绿；**审批前禁止运行**，也不得声称已通过；
  唯一顺序为 `H2 → 四个必需 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery`（`:191-194`）。
- 只读诊断命令 `backend/.venv/bin/python tools/agent_bridge/bridge.py delivery-gate <TASK-ID> --head-sha <H1> --json`
  在审批前预期非零退出，判定标准是“每个失败项都可归入预期集合”，而不是退出码为 0（`:195-203`）。
- 其他出现点均在合并前语义：§4.2 第 4 项禁止审批前声称通过（`:226-229`）；§5.6 第 6 步 **禁止运行**（`:389-394`）；
  §5.6 第 9 步 Ready 之后运行（`:407-410`）；§5.7 合并前顺序（`:416`、`:428-429`）；§7.2 仅合并前（`:574`）；
  §10 验收（`:660-661`）；§14 关闭勾选（`:734`）。全文未发现“审批前必须运行/通过 `run-release-check`”的残留。
- 与实现一致：[`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `run_release_check`（`:425-501`）
  依赖 `RELEASE_READY_STATUSES`（`:38`、`:206-213`）、三项 `quality_gates == passed`（`:214-220`）、
  `release` approved 事件与 `H1 -> H2` 绑定（`:246-303`）、`pr_not_draft`（`:463-469`）、四 checks（`:470-474`）。
  把这些作为审批前前置必然形成循环；删除后不再存在该回边。

### N2 CLOSED：快速路径包含“经理标记 Ready”

- §7.3 快速合并路径已改为 `publish-stage` 生成 `H2` → 等待四个必需 checks 全绿 → 经理标记 Ready →
  `run-release-check` → `merge-delivery`（`:591-592`）。
- 与 §5.6 第 9 步（`:407-410`）、§5.7 合并前固定顺序（`:416`）完全一致。
- 与实现一致：[`publish.py`](../../../tools/agent_bridge/publish.py) `merge_delivery` 拒绝 Draft PR（`:546-547`），
  [`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) 要求 `pr_not_draft`（`:463-469`），
  因此“四 checks → Ready → run-release-check → merge”是可执行顺序。

### N3 CLOSED：“预期未就绪失败”覆盖 `quality_gates` 非 `passed`，不吞真实失败

- §4.1 判定口径（`:168-184`）改为：`delivery-gate` 仅因尚未到 release-ready 而失败，失败项属于
  ① `manifest:status` 未到 `RELEASE_APPROVED`/`MERGED`；② `quality_gates` **尚未全部 `passed`**
  （含 `pending`，以及因上一轮审查/测试为 `failed` 但当前精确 head 已有对应角色通过结论，`code_review` 对应 TL
  `PASS`、`tests` 对应 QA 结果）；③ 必需材料未产出；④ 前序 gate 未批准或 `release` 事件缺失。
- 同时新增真实失败清单：契约缺失/多于一个/TOML 解析失败/`task_id` 不匹配、manifest/approvals 缺失或解析失败、
  `branch`/`base_branch` 错误、`release_mode` 非 `dry-run`、`required_checks` 不符、审批哈希不匹配、
  `H1 -> H2` 绑定不成立、脚本异常/超时/权限/网络/基础设施失败，以及 `run-release-check` 中的 PR 形状、
  `pr_head`、`pr_not_draft`、`required_checks` 或 `verification` 失败（`:178-184`）。
- 本轮观察到的 `code_review=failed` 属于②的“上一轮审查失败”，不再是真实失败；未把任意 `delivery-gate`
  错误归为预期。该修改不放松合并条件，只修正“预期未就绪”的判定口径。

### N4 CLOSED：Dev / 经理的 PR 状态责任已区分

- §3.3 改为“实现提交、PR 标题/正文维护归 Dev；Draft→Ready 状态转换只由经理在 `H2` 上四个必需 checks
  全绿后执行，该动作只改 PR 状态、不产生 commit、不扩大审批范围；其他时点任何角色不得标记 Ready”（`:115-117`）。
- §5.4 第 5 步保留“PR 保持 Draft，不得自行标记 Ready、merge 或推送 `main`”（`:330-334`），与 §3.3 行为一致；
  §14 增加 N1～N4 关闭勾选（`:734-737`）。
- 残留（低严重度，见 §6 L1）：§5.4 第 2 步仍写“实现提交和 PR 状态维护归 Dev”（`:325-326`），
  其中“PR 状态维护”字面仍可覆盖 Ready，建议改为“PR 标题/正文维护”以彻底对齐。行为层面无歧义。

## 4. AC-02 与 release 时序复核

### 4.1 两阶段口径可执行

| 时点 | 精确 head 必须满足 | 证据 |
| --- | --- | --- |
| 请求 `requirements`/`design`/`release` 审批前 | `backend`、`frontend`、`agent-bridge` 三个代码 checks `SUCCESS`；`delivery-gate` 仅为预期未就绪失败；无 pending/其他失败/重跑/flaky；产物哈希固定；经理独立验证；**不得运行** `run-release-check` | §4.1 `:165`、`:191-203`；§4.2 第 4 项 `:226-229` |
| 用户批准 `release` 并形成 `H2` 后、合并前 | `H2` 上四个必需 checks 全 `SUCCESS`；任一未通过禁止合并 | §4.1 `:166`；§5.6 第 9 步 `:407-410`；§5.7 `:416-424` |

### 4.2 `quality_gates` 的无循环证据链

- §4.1 明确 `quality_gates.delivery_gate = passed` 是经理在 `H1` 上依据静态事实写入的**输入声明**，不是
  `run-release-check` 的输出；证据链为 manifest `RELEASE_APPROVED` 且 `head_sha = H1`、七份必需材料齐全非空、
  `requirements`/`design` 已批准且哈希匹配、`release` 已批准且 `test-report.md`/`release.md` 哈希匹配、
  `commit_sha = H1`、`required_checks` 四项、`release_mode = dry-run`；推送前后核对 `H2^ = H1` 且
  `H1..H2` 只改两个元数据文件（`:205-211`）。
- 该声明由两次独立执行验证：`H2` 上的 `delivery-gate` CI 与 Ready 后的 `run-release-check`；声明不实会导致
  四 checks 不绿、无法 Ready、无法合并，因此不存在“A 要求 B、B 又要求 A”的循环（§4.1 `:209-211`；
  [`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `:214-220`、`:246-303`）。

### 4.3 唯一顺序与无回边

`H1` 三代码 checks + 预期失败 → 用户批准（绑定 `H1`）→ 记录 `release` 事件与 `quality_gates`、`publish-stage`
形成 `H2` → `H2` 四 checks 全绿 → 经理标记 Ready → `run-release-check` → `merge-delivery`。
该顺序在 §4.1、§4.2、§5.6 第 8～9 步、§5.7、§7.2、§7.3、§10、§14 一致，没有任何一步要求它后面的步骤先完成。
Ready 只在四 checks 之后、`run-release-check` 之前，符合 [`publish.py`](../../../tools/agent_bridge/publish.py)
`merge_delivery` 拒绝 Draft（`:546-547`）和 `run_release_check` 要求非 Draft（`:463-469`）的实现。

## 5. 其他 AC 与硬规则复核

| 项 | 结论 | 证据 |
| --- | --- | --- |
| AC-01 任务切片 | PASS | §1.1 上限表 `:35-44`、§3.1 五项触发与“先开工再补拆”禁令 `:80-90`，未被本轮改动 |
| AC-03 审批申请包 | PASS | §4.2 六项、12 行、5 分钟、80% `:220-237`；§5.0 `:249-256` |
| AC-04 续作与两次停止 | PASS | §5.0 `:251-256`；§3.2 `:101-103`；§6.3 `:514-520`；§11 `:679` |
| AC-05 bridge 预检与收尾 | PASS | §6.5 四行“禁止/允许/记录”表 `:543-550`；§3.2 `:104-105`；§5.7 `:449-459`；§11 `:682-684` |
| AC-06 复盘数据与不虚构 | PASS | 附录 C `:836-868`；否定部署表述实际扫描为空（§7） |
| 三个审批点 | 未变 | §4 `:136-156`；仍为 `requirements`、`design`、`release` |
| 哈希与 `H1 -> H2` 绑定 | 未放宽 | §4 `:151-154`；§4.1 `:205-211`；§5.6 第 8 步 `:397-406`；§9 `:620-628` |
| 分支保护与四个必需 checks | 未放宽 | §7.1 `:555-562`；§7.2 `:566-581` |
| 安全规则 | 未放宽 | §12 `:691-698`；`sessionStorage`、Dex 静态用户仅本地、禁提交 `.env`/令牌/`.agent-bridge/` 均保留 |
| 角色边界 | 未越界 | Dev 只改手册与实现报告，未改需求/设计/审批/workflow/bridge/产品代码 |

## 6. 发现与建议

以下均为非阻断项，不影响 `PASS`。

### L1（低）§5.4 第 2 步仍保留“PR 状态维护归 Dev”旧措辞

- 位置：[`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) `:325-326`；对照 `:115-117`、`:330-334`。
- 现象：§3.3 已改为“PR 标题/正文维护归 Dev”，但 §5.4 第 2 步仍写“实现提交和 PR 状态维护归 Dev”，
  字面可再次被理解为 Dev 可维护 Ready 等 PR 状态。
- 影响：与 §5.4 第 5 步“不得自行标记 Ready”存在措辞张力；因第 5 步已显式禁止，实际行为无歧义。
- 建议：把 §5.4 第 2 步改为“实现提交和 PR 标题/正文维护归 Dev”，与 §3.3 完全一致；可在后续编辑一并修正，
  不必因此重新审批或返工。

### L2（低）N3 的“当前 head 已有通过结论”在 TL 审查阶段存在一轮时序滞后

- 位置：[`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) `:172-174`；对照 §5.5 `:362-366`。
- 现象：`quality_gates.code_review = failed` 只有在当前精确 head 已有 TL `PASS` 时才归入预期。TL 审查所依据的
  head 上，`code-review.md` 仍是上一轮的未通过结论；本轮 PASS 在写入并提交后才落到新 head。
- 影响：严格逐字可能把“上一轮审查失败”误判为真实失败，与 §5.5 的 `PASS` 条件形成一轮口径滞后；实际流程中
  本轮 PASS 落入 `code-review.md` 后，审批 head 即满足条件，未造成门禁弱化。
- 建议：在 §4.1 或 §5.5 补一句“TL 本轮对当前审查 head 作出的 `PASS`（写入 `code-review.md` 后）视为对应通过
  结论”，消除时序歧义；属澄清性措辞，不改门禁。

### L3（信息）`783dbbc` 历史 check-runs 无法用白名单工具直接读取

- 现象：审查契约只允许 `gh pr view`/`gh pr checks`/`gh run view`，PR head 已前移到 `3fed6ca`，无法列出
  `783dbbc` 的历史 check-runs；`gh api`、`gh run list` 不在 `allowed_tools` 内。
- 影响：`783dbbc` 与 `3fed6ca` 的交付输入完全相同（仅多出任务契约文件），本次以 `3fed6ca` 的等价 CI 佐证；
  未虚构 `783dbbc` 的 run 编号或结论。
- 建议：经理在请求 `release` 审批时，把 `H1` 精确 head 的 run 编号与四 checks（或三代码 checks + 预期失败）
  结论写入审批包，便于审计。

## 7. 实际执行的验证

审查过程中实际执行的命令与结果（均在 `/Users/apple/.codex/worktrees/MGR-06/caigou`）：

| # | 命令 | 退出码 | 输出摘要 |
| --- | --- | --- | --- |
| 1 | `git rev-parse 783dbbc` | 0 | `783dbbc6ec2bce76a616b38f5b3168910922bfc1` |
| 2 | `git diff --stat main...783dbbc` | 0 | 8 文件，2127 insertions，56 deletions |
| 3 | `git diff --name-status main...783dbbc` | 0 | 仅交付文档、手册与任务契约 |
| 4 | `git show --stat 5d15191` | 0 | 仅 `MANAGER_PLAYBOOK.md` 与 `implementation.md` |
| 5 | `git show --stat 783dbbc` | 0 | 仅 `manifest.toml` |
| 6 | `git diff --name-status 5d15191..783dbbc` | 0 | 仅 `manifest.toml`（经理元数据） |
| 7 | `git diff --name-status 783dbbc..3fed6ca` | 0 | 仅任务契约文件（经理复审契约） |
| 8 | `gh pr view 7 --json ...` | 0 | head `3fed6ca`、`OPEN`、`isDraft=true`、`MERGEABLE` |
| 9 | `gh pr checks 7` | 1（含失败 check） | backend/agent-bridge/frontend pass、delivery-gate fail |
| 10 | `gh run view 49066214311 --log-failed` | 0 | 8 项失败均为预期未就绪集合 |
| 11 | `shasum -a 256 requirements.md` | 0 | `2ed550824ecf2a4b06e724c77ac7089764384c65415af46ee577729f4e62f7ba` |
| 12 | `shasum -a 256 design.md` | 0 | `d38444292aa3f7c632e388ead8d3adb8da59697d28d89cbfae7ce3166b5c9363` |
| 13 | 手册链接检查（Python） | 0 | `broken links: []` |
| 14 | 手册否定部署表述检查（Python） | 0 | `affirmative deployment claims: []` |
| 15 | `rg -c` 章节/关键词（两阶段、四 checks、Ready、N3、timeout、v1.1/v1.2、附录来源） | 0 | 分别命中 10/22/11/19/3/2/12/7 行 |
| 16 | `git diff --check` | 0 | 无输出 |
| 17 | `git diff --stat` | 0 | 本报告 `code-review.md`（TL 修改）与工作区 `manifest.toml`（经理未提交改动） |

本报告自身元数据验证（契约 `verification` 全部实际执行，结果见 §9）。

## 8. 残余风险

- **N3 一轮时序滞后（L2）**：若不在审批 head 上落定 TL `PASS`，`code_review=failed` 的归类可能被逐字读成真实失败。
  建议按 L2 补澄清句，不改变门禁。
- **§5.4 措辞残留（L1）**：不影响行为，但建议在后续编辑统一为“PR 标题/正文维护”。
- **精确 head 证据限制（L3）**：`783dbbc` 历史 check-runs 未能直接读取；`release` 审批包应记录 `H1` 的 run 编号与结论。
- **`delivery-gate` 实现依赖**：两阶段口径以当前 [`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) 为准；
  若未来改为 gate-aware 模式，§4.1、§5.6、§7.2/§7.3 必须同步更新。
- **PR 同时包含 v1.1 与 v1.2**：`release` 审批必须覆盖完整 diff，申请包与 PR 正文已要求写明。
- **SPEC-03 flaky 风险仍在**：2 次前端 CI 失败与 6 个 QA job 说明规则只能降低复发概率，不能消除。
- **真实 GitHub 侧能力**：分支保护、真实 checks 与 PR 仍由经理在授权后执行；本次未声称验证真实生产部署。

## 9. 契约 `verification` 执行结果

以下为 Revision 4 契约 `verification` 的命令与实测结果（均在 `/Users/apple/.codex/worktrees/MGR-06/caigou` 执行）：

| # | 命令 | 退出码 | 输出摘要 |
| --- | --- | --- | --- |
| 1 | `test -s docs/delivery/MGR-06/code-review.md` | 0 | 文件存在且非空 |
| 2 | `rg -n '结论：PASS' docs/delivery/MGR-06/code-review.md` | 0 | 命中 `**结论：PASS**` |
| 3 | `rg -n 'N1' docs/delivery/MGR-06/code-review.md` | 0 | 命中 N1 |
| 4 | `rg -n 'N2' docs/delivery/MGR-06/code-review.md` | 0 | 命中 N2 |
| 5 | `rg -n 'N3' docs/delivery/MGR-06/code-review.md` | 0 | 命中 N3 |
| 6 | `rg -n 'N4' docs/delivery/MGR-06/code-review.md` | 0 | 命中 N4 |
| 7 | 契约中的禁用字面检查（`python3`，脚本按契约原文执行，本报告不复述该字面） | 0 | `old conclusion literal present: False` |
| 8 | `git diff --check` | 0 | 无输出 |
| 9 | `git diff --stat` | 0 | 2 文件：本报告 `code-review.md` 与本工作区既有 `manifest.toml`（经理未提交改动，非本次 TL 修改） |

说明：契约禁止写入的两类历史结论字面已从本报告清除；`docs/delivery/MGR-06/` 下其余文档仍含该历史字面，
但不在本 revision 的 `allowed_paths` 内，本次未修改，仅在此如实记录。
