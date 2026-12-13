# MGR-06 经理手册交付效率优化 技术方案

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 2 |
| Spec | MGR |
| 阶段 | 技术设计（design） |
| 角色 | TL（受开发经理管理） |
| 状态 | 待用户 `确认技术方案`（Revision 2） |
| 日期 | 2026-12-13 |
| 依据需求 | [`requirements.md`](requirements.md)（Revision 2，用户已 `确认需求`，SHA-256 `2ed550824ecf2a4b06e724c77ac7089764384c65415af46ee577729f4e62f7ba`） |
| 依据审查 | [`code-review.md`](code-review.md)（对 design Revision 1 与手册 v1.2 的审查，结论 `CHANGES_REQUESTED`，F1～F8） |
| 目标产物 | [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) v1.2（累计 v1.1 + v1.2） |

> 本方案只设计经理手册的最终内容与验证方式，不修改手册、任务契约、代码、测试、workflow、bridge、
> `manifest.toml` 或 `approvals.toml`。实现由经理另建任务或返工任务分派。

## 1. 方案结论

继续采用“单文件、定点修改、不重构”的方案，并在 Revision 2 中把 checks 口径改成可执行的两阶段时序：

1. 只修改 `docs/development/MANAGER_PLAYBOOK.md`；`AGENTS.md`、`docs/delivery/README.md`、任务模板、
   workflow 和 bridge 均不改。手册版本仍为 v1.2：v1.2 尚未合并、没有外部读者，本次返工在 v1.2 内修正，
   不升 v1.3。
2. 请求 `requirements`/`design`/`release` 审批前，精确 head 上只需要三个代码 checks
   （`backend`、`frontend`、`agent-bridge`）为 `SUCCESS`，`delivery-gate` 只允许是**预期未就绪失败**。
3. 用户 `批准上线` 并形成 `H2` 后、合并前，`H2` 上四个必需 checks（含 `delivery-gate`）必须全部
   `SUCCESS`；任一未通过即不得合并。
4. Draft PR 的 Ready 转换只有一个受控时点和一个责任人：`H2` 四个必需 checks 全绿后由经理标记 Ready；
   该动作只改 PR 状态，不产生 commit，不扩大审批范围，也不能替代任何 checks；其他时点任何角色不得标记 Ready。
5. 其余定点修正：§5.4 改为“更新既有 Draft PR”，不再重复创建；§10 验收清单按阶段区分；
   附录 C 修正数据来源口径；§3.2 补 `timeout_seconds` 1800～3600 区间说明；
   明确 MGR-06 实际交付范围含 v1.1 与 v1.2，`release` 审批覆盖 PR 完整 diff。

本方案不放宽三个审批点、审批哈希/commit 绑定、分支保护、四个必需 checks、dry-run 或安全要求。

## 2. 现状与差距（F1～F8）

`code-review.md` 对分支上已有的手册 v1.2 与 design Revision 1 给出以下问题；本次返工必须逐条消除。

| 编号 | 问题 | 影响 | 本设计的处置 |
| --- | --- | --- | --- |
| F1 | §5.5 TL 审查要求精确 head 上四个 checks 全绿 | `delivery-gate` 在 `IN_REVIEW` 必然失败，TL 永远无法 `PASS` | §5.5 改为“三个代码 checks `SUCCESS` + `delivery-gate` 预期未就绪失败”；见 §4.2 |
| F2 | §4.1/§4.2/§5.6 在请求发布审批前要求四 checks 全绿 | `delivery-gate` 要求 manifest 已 `RELEASE_APPROVED` 且 release 事件已批准，形成循环依赖 | 请求审批前只要求三个代码 checks；`H2` 后才要求四 checks 全绿；见 §4.2、§4.4 |
| F3 | §5.4 Dev 等待四个 checks，失败即回 Dev | 预期 `delivery-gate` 失败被误判为 CI 失败，Dev 无法进入 TL 审查 | §5.4 改为等待三个代码 checks；见 §4.2 |
| F4 | Draft PR Ready 无唯一责任人；§13 又要求直接合并 Draft PR | `merge-delivery` 明确拒绝 Draft PR，合并死锁 | 新增唯一受控 Ready 转换点与责任人；见 §4.3、§5 |
| F5 | §5.4 第 5 步仍要求 Dev“创建 Draft PR” | 与阶段 0 骨架重复，PR 编号可能不一致 | 改为“更新既有 Draft PR”；见 §5 |
| F6 | 分支叠加未合并的 v1.1，PR diff 同时含 v1.1 与 v1.2 | 审批范围与审计可能失真 | 明确实际交付范围与审批覆盖；见 §4.8 |
| F7 | 附录 C 把不可读的 `delivery.json` 列为数据来源 | 读者误以为已现场复核 | 修正来源口径，只引用 v1.1 附录记录与测试报告 revision 13；见 §4.7 |
| F8 | §10 验收清单未区分阶段 | 放大 F1～F3 的误读 | §10 按 `IN_REVIEW`/`IN_QA` 与 release/合并阶段分列；见 §5 |
| 审查建议 | §3.2 `timeout_seconds` 1801～3600 的处置未写明 | 契约校验口径不完整 | 补“1800～3600 需说明原因，超过 3600 需证明无法拆分”；见 §4.9 |

## 3. 目标结构（v1.2 返工后）

保持 v1.1/v1.2 的章节骨架，避免读者重新学习手册；只调整下列章节。

| 章节 | 处置 | 说明 |
| --- | --- | --- |
| 文档头表 | 保留 | 版本保持 v1.2；生效日期不变 |
| §1 目的与效力、§1.1 效率原则 | 保留 | 上限表与例外记录规则不动 |
| §2 角色与边界、§2.1 | 保留 | 不新增角色；Ready 转换写入手册流程，不改角色产物职责 |
| §3.1 任务编号与拆分 | 保留 | 五项拆分触发与上限不动 |
| §3.2 任务契约 | 微调 | `timeout_seconds` 补 1800～3600 区间说明 |
| §3.3 分支与交付 | 调整 | Draft PR 仅在 §5.6 规定的时点由经理标记 Ready，区分阶段 0 禁令与发布阶段受控转换 |
| §4 三个审批点 | 保留 | 审批点、哈希/`H1 -> H2` 绑定不变 |
| §4.1 审批前置条件 | 调整 | 改为两阶段：请求审批 = 三个代码 checks + 预期未就绪失败；`H2` 后 = 四个必需 checks 全绿 |
| §4.2 审批申请包 | 微调 | 第 3、4 项按两阶段口径表述；release 申请包写明实际交付范围 |
| §5.0 通用执行节奏 | 保留 | 80%、同 revision 续作、两次无效停止不动 |
| §5.1 阶段 0 | 微调 | 创建分支与 Draft PR 骨架；明确此时不得标记 Ready |
| §5.2 PM 需求、§5.3 TL 方案 | 保留 | 已只引用 §4.1，无需重复 |
| §5.4 Dev 实现 | 调整 | 更新既有 Draft PR；等待三个代码 checks；预期 `delivery-gate` 失败不阻断 |
| §5.5 TL 审查 | 调整 | `PASS` 与进入 QA 的条件改为三个代码 checks 全绿 + 预期未就绪失败 |
| §5.6 QA 与发布准备 | 调整 | 请求发布审批 = `H1` 三个代码 checks；`H2` 后四 checks 全绿再由经理标记 Ready；发布申请包写明 v1.1+v1.2 |
| §5.7 合并与收尾 | 微调 | 合并前增加“PR 已 Ready”与 `H2` 四 checks 全绿的前置条件 |
| §6.1～§6.4 | 保留 | 预检与 bridge 规范不动 |
| §6.5 工具异常快速恢复 | 保留 | 四行“禁止/允许/记录”表不动 |
| §7 分支保护与合并 | 保留 | 必需 checks 列表、strict、禁止直推均不变 |
| §8～§12 | 保留 | 状态机、审批记录、安全不动 |
| §13 本轮授权边界 | 微调 | “已审批的 Draft PR”改为“已审批且已标记 Ready 的 PR” |
| §14 落地检查清单 | 微调 | v1.2 勾选项按两阶段口径与 Ready 责任人重写 |
| 附录 A/B | 保留 | 命令与入口不动 |
| 附录 C | 调整 | 数据来源改为 v1.1 附录记录 + 测试报告 revision 13，写明未现场复核 |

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

这是本次修订的核心。审批前置分成两个明确时点：

| 阶段 | 时点 | 精确 head 上必须满足 |
| --- | --- | --- |
| 第一阶段：请求审批 | 请求 `requirements`/`design`/`release` 任一 gate 的用户确认前 | `backend`、`frontend`、`agent-bridge` 三个代码 checks 为 `SUCCESS`；`delivery-gate` 只允许是**预期未就绪失败**；无 pending、无其他失败、无等待重跑、无已知 flaky；产物 SHA-256 已固定；经理已独立验证 |
| 第二阶段：合并前 | 用户批准 `release` 并形成 `H2` 后 | `H2` 上四个必需 checks（`backend`、`frontend`、`agent-bridge`、`delivery-gate`）全部 `SUCCESS`；任一未通过即禁止合并 |

“预期未就绪失败”的唯一判定口径：`delivery-gate` 仅因 manifest 状态尚未到 `RELEASE_APPROVED`/`MERGED`、
`quality_gates` 尚为 `pending`、必需材料缺失或前序 gate 尚未批准而失败。除这四类原因外的任何错误
（脚本异常、哈希不匹配、契约解析失败、分支/PR 形状错误、基础设施失败等）都不是预期未就绪失败，
必须视为真实失败处理。不得把“预期未就绪失败”扩大为任意 `delivery-gate` 错误。

为什么不能把四个必需 checks 全绿作为请求审批的前置条件：

- `backend`、`frontend`、`agent-bridge` 工作流只在 `pull_request` 与 `push main` 触发，必须有 PR 才能取得
  精确 head 的 check 结果；阶段 0 创建的 Draft PR 已满足这一前提。
- `delivery-gate` 要求 `manifest.status` 属于 `RELEASE_APPROVED`/`MERGED`，且全部材料与三个 gate 已批准
  （`tools/agent_bridge/delivery_gate.py` 的 `RELEASE_READY_STATUSES` 与 `quality_gate:*` 校验），
  而 `release` 审批正是用户在看到申请后才作出。请求审批前它不可能 `SUCCESS`。
- 因此 `release` 审批请求绑定的是 `H1` 上“三个代码 checks 全绿 + `delivery-gate` 预期未就绪失败”，
  `H2` 才是四 checks 全绿的时点。

`H2` 上四 checks 全绿的可执行前置（经理在记录审批、推送 `H2` 前必须如实完成，不得提前置位）：

- manifest 状态为 `RELEASE_APPROVED`，`head_sha` 为 `H1`，`quality_gates.code_review`、`tests`、
  `delivery_gate` 依据 TL `PASS`、QA 测试通过和本地 `run-release-check` 如实置为 `passed`。
- 七份必需材料齐全且 `requirements`/`design`/`release` 三个 gate 的 approved 事件哈希匹配。
- `publish-stage` 生成的 `H2` 紧邻 `H1`，只修改 `approvals.toml`/`manifest.toml`。
- 若 `H2` 上任一 check 失败（含 `delivery-gate` 的真实失败），不得合并；按审批失效规则重新测试和
  重新请求用户 `批准上线`。

约束：

- CI 运行中、失败、等待重跑或存在未解决审查意见时，禁止请求审批；禁止要求用户“先批准、后修复”。
- 审批绑定产物哈希；`release` 另绑定 `H1`；`H1 -> H2` 元数据提交例外不变。
- 保留 SPEC-03 反例：2 次 `frontend` CI 失败、1 次 `release` 审批因测试修复失效。
- 若未来改造 `delivery-gate` 为 gate-aware 模式，手册 §4.1 必须同步更新，不得只改一处。

### 4.3 Draft PR 的 Ready 转换（AC-02）

- 唯一时点：`H2` 上四个必需 checks 全部 `SUCCESS` 之后、执行 `merge-delivery` 之前。
- 唯一责任人：经理。
- 动作边界：只把 PR 从 Draft 改为 Ready，不产生 commit、不修改文件、不改变 `H2` head、
  不扩大审批范围，也不替代任何 checks。`merge-delivery` 对 Draft PR 直接报错，因此 Ready 是合并的必要前置。
- 禁止时点：阶段 0 创建骨架时、Dev 实现与返工期间、TL 审查期间、QA 测试期间、`H2` 四 checks 全绿之前，
  任何角色（含经理、Dev）不得标记 Ready。
- 标记 Ready 后不得再推送任何 commit；若有代码、测试、报告、发布清单或元数据变化，审批按失效规则处理，
  必须先重新审查、测试和 `批准上线`，再重新走 `H2 → 四 checks → Ready → merge`。

### 4.4 审批申请包（AC-03）

保留六项固定内容、12 行上限、5 分钟时效与全角色 80% 收口；第 3、4 项按 Revision 2 调整：

1. `TASK-ID`、当前 revision 和审批 gate。
2. 绑定产物名与 SHA-256 前 12 位；三个 gate 均附精确 head 短 SHA；`release` 另附 `H1` 短 SHA。
3. `git diff --stat` 摘要与 AC 覆盖结论；`release` gate 必须注明“审批覆盖 PR 完整 diff，同时包含
   v1.1 与 v1.2，`main` 尚无 v1.1 基线”。
4. 实际执行的测试/迁移/CI 结果：三个 gate 均列出三个代码 checks 为 `SUCCESS` 与 `delivery-gate` 的
   预期未就绪状态；`release` gate 另注明“合并前 `H2` 四 checks 全绿”的判定条件，不得预先声称
   `delivery-gate` 已 `SUCCESS`。
5. 剩余风险、明确非目标和回滚方式。
6. 一句明确的请求（如“如同意请回复 `确认技术方案`”）。

时效与收口：适用 checks 转绿后 5 分钟内发出；员工在预计用时 80% 前停止扩展实现或测试，
最后 20% 用于写报告、核对 diff 和整理证据。

### 4.5 预算收口、续作与停止（AC-04）

沿用 v1.2 的集中定义，不改变内容：80% 收口、同一 revision 续作（记录“续作原因”和
“上一会话完成到哪一步”）、revision 提升条件、同一失败现象连续两次修复无效即停止盲试。

### 4.6 bridge 预检与收尾恢复（AC-05）

沿用 v1.2 的四行表，每行必须有“禁止 / 允许 / 记录”：

| 现象 | 禁止 | 允许 | 记录 |
| --- | --- | --- | --- |
| `verification` 含 `!`、复杂管道或重定向 | 换普通 shell 绕过门禁、把失败解释为环境问题 | 改写为 argv/`&&`/`cd`；否定断言用 `python3 -c` 或 `test`；重新预检 | 失败命令与改写后命令 |
| `merge-delivery` 返回非零 | 直接重试 merge、改写本地 `main` | 先 `gh pr view` 与 `git fetch origin`；PR 已 `MERGED` 只补 bridge/manifest 记录；仍 `OPEN` 才排查门禁或网络 | `merge_reconciliation` |
| `git ls-remote` 或远端分支删除超时 | 反复重试同一网络命令、跳过远端清理 | 用 `gh api` 读取/删除 `git/ref/heads/task/<TASK-ID>` | `remote_method` |
| `cleanup-delivery` 后状态读取异常 | 清理后继续运行 `delivery-status`、让 bridge 补建占位文档 | `cleanup-delivery` 作为最后一步；审计使用清理前快照与 `.agent-bridge/deliveries/<TASK-ID>/delivery.json`；单独修复 bridge | 清理前快照与异常现象 |

### 4.7 时效复盘与不虚构（AC-06）

- 附录 C 保留九项实测数据：13 个 bridge job、约 118 分钟、约 73 文件/13,533 行、
  Dev 59.7/QA 31.5/TL 23.9/PM 2.9 分钟、1 次并发缺陷返工、2 次前端 CI 失败、6 个 QA job、
  1 次 `release` 审批失效、约 8 小时 54 分等待；不得删除或美化。
- 来源口径改为两句话，不得自相矛盾：
  1. 数据按 v1.1 附录记录（提交 `aef9176`）与
     [`SPEC-03-01/test-report.md`](../SPEC-03-01/test-report.md) revision 13 整理。
  2. `.agent-bridge/deliveries/SPEC-03-01/delivery.json` 在本 worktree 不可读，本任务**未**现场复核逐 job
     时长；需要精确时长时由经理在可访问 bridge 数据的环境中补充核对，不得凭推测补数。
- 不得暗示已重新核验 PR #6、CI run 或合并提交；这些是 v1.1 记录值。
- 全文不得出现“已上线”“已部署生产”“已通知客户”等肯定表述；`release_mode` 固定 `dry-run`；
  真实 CI、分支保护和 PR 仍标注为“待经理在真实仓库执行”。

### 4.8 实际交付范围与审批覆盖

- MGR-06 的**实际交付范围**是 v1.1 与 v1.2 的累计手册变化，不是仅 v1.2 的定点修改。
- `main` 当前仍是 v1.0；v1.1 提交 `aef9176` 不是 `main` 的祖先。因此 PR diff、以及 `release` 审批绑定的
  代码提交 `H1`，覆盖 v1.1 与 v1.2 的全部手册改动。
- **审批覆盖**：`release` 审批覆盖该 PR 的完整 diff。审批申请包、PR 正文和 `release.md` 必须明确写出
  “`main` 尚无 v1.1 基线、本 PR 同时交付 v1.1 与 v1.2”，不得让读者误以为只批准了 v1.2 的定点修改。
- 若后续改为先合并 v1.1、再单独交付 v1.2，实际交付范围与 `H1` 覆盖面随之变化，必须重新确认需求与审批。

### 4.9 `timeout_seconds` 区间（§3.2）

- 默认不超过 1800 秒。
- 1800～3600 秒必须在任务契约中说明原因（例如含全量测试或迁移演练），并写明预计耗时。
- 超过 3600 秒必须证明任务无法进一步拆分，并记录原因；不得以延长超时代替拆任务。
- 单条 `verification` 命令仍默认不超过 5 分钟，全量测试放在最后。

## 5. 逐节修改清单（最小变更）

实现或返工任务只允许修改 `docs/development/MANAGER_PLAYBOOK.md`。改动如下：

| 位置 | 动作 | 目标内容 |
| --- | --- | --- |
| 文档头表 | 保留 | 版本保持 v1.2，生效日期不变 |
| §3.2 | 微调 | `timeout_seconds` 补“默认 ≤1800；1800～3600 说明原因；>3600 证明无法拆分” |
| §3.3 | 调整 | 阶段 0 由经理创建分支与 Draft PR 骨架；明确“仅在 `H2` 四 checks 全绿后由经理标记 Ready，其他时点任何角色不得标记 Ready”，并保留“经理不得代替 Dev 实现” |
| §4.1 | 调整 | 改为 §4.2 的两阶段表：请求审批 = 三个代码 checks `SUCCESS` + `delivery-gate` 预期未就绪失败；`H2` 后 = 四个必需 checks 全绿才可合并；保留 `delivery-gate` 阶段语义说明与 SPEC-03 反例 |
| §4.2 | 微调 | 第 3 项补 release 审批覆盖 v1.1+v1.2；第 4 项改为“三个 gate 均列三个代码 checks + `delivery-gate` 预期状态，release 注明合并前 `H2` 四 checks 全绿条件” |
| §5.1 第 6 步 | 微调 | 创建分支与 Draft PR 骨架后写明“此时不得标记 Ready；Ready 只在 `H2` 四 checks 全绿后由经理执行” |
| §5.4 第 2 步 | 保留 | 使用阶段 0 分支与既有 Draft PR |
| §5.4 第 5 步 | 调整 | 删除“创建 Draft PR”，改为“推送到阶段 0 已创建的 `task/<TASK-ID>` 分支，并**更新既有 Draft PR** 的标题/正文；不得重复创建 PR 或分支；PR 保持 Draft，不得自行标记 Ready 或 merge” |
| §5.4 第 7～8 步 | 调整 | 等待三个代码 checks；`delivery-gate` 的预期未就绪失败不阻断，其他 CI 失败回 Dev；实现与三个代码 checks 通过后进入 `IN_REVIEW` |
| §5.5 第 5、7 步 | 调整 | `PASS` 与进入 QA 的条件为三个代码 checks `SUCCESS` + `delivery-gate` 预期未就绪失败；真实失败不得 `PASS` |
| §5.6 第 6 步 | 调整 | 请求发布审批前：`H1` 上三个代码 checks `SUCCESS`、`delivery-gate` 预期未就绪失败，并确认 `quality_gates` 与材料已如实就绪 |
| §5.6 第 8～9 步 | 调整 | 用户批准后记录 `H1`、置 `RELEASE_APPROVED`、`publish-stage` 形成 `H2`；`H2` 后等待四个必需 checks；四 checks 全绿后由经理标记 Ready，再合并；任一 check 失败重新审批 |
| §5.6 发布申请包 | 微调 | 申请包写明实际交付范围与审批覆盖（v1.1+v1.2） |
| §5.7 合并前检查 | 微调 | 增加“PR 已由经理在 `H2` 四 checks 全绿后标记 Ready”；保留四 checks 全绿、`release_binding_valid` 等检查 |
| §10 验收清单 | 调整 | 分阶段：`IN_REVIEW`/`IN_QA` 只要求三个代码 checks `SUCCESS`，`delivery-gate` 预期未就绪失败不算验收失败；release/合并阶段才要求 `H1` 三 checks 与 `H2` 四 checks 全绿，并核对 Ready 责任人与时点 |
| §13 | 微调 | “已审批的 Draft PR”改为“已审批且已标记 Ready 的 PR” |
| §14 | 微调 | v1.2 勾选项按两阶段 checks 与 Ready 责任人重写 |
| 附录 C | 调整 | 数据来源改为 v1.1 附录记录（`aef9176`）+ 测试报告 revision 13；写明 `delivery.json` 不可读、未现场复核；九项数字不删改 |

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

- 落地：§4.1（两阶段表）、§4.2（申请包第 4 项）、§5.1（阶段 0）、§5.4、§5.5、§5.6、§5.7、§10、
  §13（Ready 责任人）。
- 判定：请求 `requirements`/`design`/`release` 审批前只要求三个代码 checks `SUCCESS` +
  `delivery-gate` 预期未就绪失败；`H2` 后合并前要求四个必需 checks 全 `SUCCESS`；
  Ready 唯一时点（`H2` 四 checks 全绿后）与唯一责任人（经理）可核对；保留 2 次前端 CI 失败与
  1 次 `release` 失效反例。
- 验证：关键词“两阶段”“三个代码 checks”“预期未就绪失败”“H2 上四个必需 checks”存在；
  人工核对 §5.4/§5.5/§5.6 不再出现“非 release 阶段四 checks 全绿”。
- 结论：可满足；设计 Revision 1 中 `release` 行要求 `H1` 四 checks 全绿的表述已被本 Revision 2 取代。

### AC-03 审批申请包必须在 CI 转绿后按固定结构及时发出

- 落地：§4.2（六项、12 行、5 分钟、80%）。
- 判定：六项固定内容与 12 行同时存在；release 申请包列出三个代码 checks 与 `delivery-gate` 预期状态，
  注明合并前 `H2` 四 checks 全绿条件，并写明实际交付范围（v1.1+v1.2）。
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

```bash
test -s docs/delivery/MGR-06/design.md
rg -n '^## ' docs/delivery/MGR-06/design.md
rg -n '两阶段|三个代码 checks|预期未就绪失败|H2.*四个必需 checks' docs/delivery/MGR-06/design.md
rg -n 'Draft PR|标记 Ready|经理' docs/delivery/MGR-06/design.md
rg -n 'v1\.1|v1\.2|实际交付范围|审批覆盖' docs/delivery/MGR-06/design.md
rg -n '更新既有 Draft PR|不得.*创建|§10|附录 C|1800' docs/delivery/MGR-06/design.md
python3 -c 'import sys,pathlib,re; p=pathlib.Path("docs/delivery/MGR-06/design.md"); text=p.read_text(encoding="utf-8"); links=re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", text); bad=[l for l in links if not l.startswith(("http://","https://","mailto:")) and not (p.parent/l).resolve().exists()]; print("broken links:", bad); sys.exit(1 if bad else 0)'
git diff --check
```

判定：前六条 `rg` 均有命中；链接检查输出 `broken links: []` 且退出码 0；`git diff --check` 无输出。
实际执行结果见本修订的交付报告，不在设计文档内伪造输出。

### 7.2 实现或返工任务应执行的验证

`verification` 必须是 bridge 可解析的非交互命令，按“静态 → 关键词/一致性 → 链接 → diff”排序：

```bash
test -s docs/development/MANAGER_PLAYBOOK.md
rg -n '^## (1|3|4|5|6|7|10|13|14)\.|^## 附录 C' docs/development/MANAGER_PLAYBOOK.md
rg -n '两阶段|三个代码 checks|预期未就绪失败' docs/development/MANAGER_PLAYBOOK.md
rg -n 'H2.*四个必需 checks|四个必需 checks.*SUCCESS' docs/development/MANAGER_PLAYBOOK.md
rg -n '标记 Ready|更新既有 Draft PR|不得重复创建' docs/development/MANAGER_PLAYBOOK.md
rg -n '1800|3600|无法拆分' docs/development/MANAGER_PLAYBOOK.md
rg -n 'v1\.1|v1\.2|完整 diff|covers' docs/development/MANAGER_PLAYBOOK.md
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
- `git diff --stat` 只出现 `docs/development/MANAGER_PLAYBOOK.md`（返工任务另允许
  `docs/delivery/MGR-06/implementation.md` 由其任务契约声明）。

人工一致性核对（必须由经理或 TL 完成）：

- §4.1、§4.2、§5.1、§5.4、§5.5、§5.6、§5.7、§10、§13、§14 对 checks 的表述只有两种：
  “三个代码 checks + `delivery-gate` 预期未就绪失败”与“`H2` 四 checks 全绿”。
- 全文不存在“非 release 阶段四 checks 全绿”的表述。
- Ready 的时点与责任人唯一，且与 `merge-delivery` 拒绝 Draft PR 的行为一致。
- 附录 C 不暗示已现场复核 `delivery.json`。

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
| R2 | 经理被理解为可提前标记 Ready | checks 未全绿时 PR 进入可合并状态，绕过门禁 | 唯一时点（`H2` 四 checks 全绿后）与唯一责任人（经理），且 Ready 不替代 checks |
| R3 | 文档型 PR 仍触发 backend/frontend 全量 CI | 审批前等待时间增加 | 属于既有门禁成本；拆小任务后单次改动小，CI 仍是必要证据 |
| R4 | 上限过紧，迁移演练或真实并发测试被误判超限 | 为拆分牺牲验证质量 | 保留“必要工作可超限但须记录原因”的例外，且不得常态化 |
| R5 | 同 revision 续作被滥用为无限返工 | 任务不收敛 | 同时保留 revision 提升条件与“两次无效停止” |
| R6 | bridge/收尾规则被误读为绕过门禁 | 合并或审计失真 | §6.5 明确禁止动作，只允许补记录、换通道、用快照审计 |
| R7 | 复盘数据被扩写为生产成效 | 对外表述失实 | 附录 C 固定数据与来源；否定表述检查；`release_mode = dry-run` |
| R8 | `delivery.json` 不可读，逐 job 时长无法现场复核 | 数据引用受限 | 只引用 v1.1 附录记录与测试报告 revision 13；精确时长待经理在可访问环境补证 |
| R9 | SPEC-03 的 flaky 风险仍在 | 下一任务仍可能 CI 失败 | 精确 head 全绿、80% 收口、两次无效停止只能降低概率，不能消除 |
| R10 | PR 同时包含 v1.1 与 v1.2，审批范围被误读 | 用户批准范围小于实际合并内容 | §4.8 与申请包、PR 正文、`release.md` 明确完整 diff 与审批覆盖 |
| R11 | 经理提前把 `quality_gates` 置为 `passed` 以让 `H2` 变绿 | 门禁表面通过但证据失真 | §4.2 要求依据 TL `PASS`、QA 结果与本地 `run-release-check` 如实置位；`delivery-gate` 的哈希与材料校验仍独立生效 |

## 10. 范围外

- 不修改三个用户审批点、审批哈希/`H1 -> H2` 绑定、分支保护、必需 checks 和测试要求。
- 不修改产品功能、接口、数据模型、前端页面、迁移、workflow、bridge 或任务模板。
- 不重新执行或改写 SPEC-03 已合并的审批历史。
- 不执行真实生产部署、生产迁移、DNS/证书变更或客户通知；`release_mode` 固定 `dry-run`。
- 不决定是否上线；上线判断仍由用户作出。
- 不在本任务内调整 1.5 人日/20 文件/12 AC/60 分钟等数值。

## 11. 依赖与需确认项

1. **两阶段 checks 口径**：`requirements.md` Revision 2 已获用户 `确认需求`；本设计将其落为手册条款，
   需用户在本设计 `确认技术方案` 时一并确认。
2. **Draft PR Ready 责任人**：唯一时点为 `H2` 四 checks 全绿后，唯一责任人为经理；该动作不产生 commit、
   不扩大审批范围。需用户确认此规则口径。
3. **实际交付范围**：MGR-06 的 PR 同时交付 v1.1 与 v1.2，`release` 审批覆盖完整 diff；
   若用户希望拆分交付，需先合并 v1.1 并重新确认需求与审批。
4. **实现任务分配**：建议经理新建一个文档返工任务，`allowed_paths` 仅
   `docs/development/MANAGER_PLAYBOOK.md`，`forbidden_paths` 覆盖其余全部路径；由 TL 复审、
   QA 核对链接与命令、经理执行合并与 dry-run。

## 12. 结论

Revision 2 把 checks 口径改成“请求审批三 checks + 预期未就绪失败 / `H2` 后四 checks 全绿”两阶段，
明确 Draft PR Ready 的唯一时点与责任人，并同步修正 §5.4、§10、附录 C、`timeout_seconds` 与实际交付范围。
除上述规则口径需用户随 `确认技术方案` 一并确认外，AC-01～AC-06 均可在现有手册基础上通过定点修改满足；
不改变任何审批、分支、安全硬规则。
