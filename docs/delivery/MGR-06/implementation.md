# MGR-06 实现报告

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 5 |
| Spec | MGR |
| 阶段 | implementation |
| 角色 | Dev（受开发经理管理） |
| 日期 | 2026-12-13 |
| 依据 | [`requirements.md`](requirements.md)（Revision 2）、[`design.md`](design.md)（Revision 3）、[`code-review.md`](code-review.md)（Revision 2，N1～N5） |
| 目标产物 | [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) v1.2 |

## 0. 修订记录

| Revision | 日期 | 变更摘要 |
| --- | --- | --- |
| 3 | 2026-12-13 | 首次把经理手册从 v1.1 升至 v1.2，落地 AC-01～AC-06（§1～§6 为该次记录，作为历史保留）。 |
| 4 | 2026-12-13 | 按 TL 审查 F1～F8 返工：§4.1 改为两阶段 checks；§5.4/§5.5/§5.6 统一为“请求审批三代码 checks + `delivery-gate` 预期未就绪失败、`H2` 后四 checks 全绿”；Draft PR Ready 唯一时点与责任人；§5.4 改为更新既有 Draft PR；§10 按阶段区分；附录 C 修正来源；§3.2、§3.3、§4.2、§5.1、§5.7、§13、§14 同步（详见 §7）。 |
| 5 | 2026-12-13 | 按设计 Revision 3 关闭复审 N1～N4：审批前删除 `run-release-check` 前置，改用只读 `delivery-gate` 诊断；明确 `quality_gates.delivery_gate` 为经理按静态证据链写入的输入声明；快速路径补“经理标记 Ready”；“预期未就绪失败”覆盖 `quality_gates` 尚未全部 `passed`；§3.3 区分 Dev 维护 PR 标题/正文与经理独占 Draft→Ready（详见 §8）。 |

> §1～§6 是 Revision 3 首次实现的记录，保留为历史事实；Revision 4 的返工与验证见 §7。

## 1. 实现摘要

按已确认设计对经理手册做“单文件、定点修改、不重构”升级：`docs/development/MANAGER_PLAYBOOK.md`
从 v1.1 升至 v1.2。保留 v1.1 既有有效内容，未删除任何 AC 相关规则；主要调整集中在 §4.1、§5.1、
§6.5 和附录 C，并新增本实现报告。

本次未修改需求、设计、任务契约、审批记录、workflow、bridge、代码或依赖。

## 2. 修改文件

| 文件 | 动作 | 说明 |
| --- | --- | --- |
| `docs/development/MANAGER_PLAYBOOK.md` | 修改 | v1.1 → v1.2，按设计逐条落地 AC-01～AC-06 |
| `docs/delivery/MGR-06/implementation.md` | 新增 | 本实现报告 |

> 工作区中 `docs/delivery/MGR-06/manifest.toml` 存在修改（`status` 改为 `IN_DEVELOPMENT`、追加 bridge job ID），
> 该改动由经理在本任务分派时写入，不是本次 Dev 修改；Dev 未触碰该文件。

## 3. AC 映射

| AC | 落地位置 | 具体改动 |
| --- | --- | --- |
| AC-01 任务切片 | §1.1、§3.1 | 保留 1.5 人日/20 文件/12 条 AC 上限与 30/45/60 分钟 job 目标；§1.1 补例外记录落点与 §3.1 交叉引用；§3.1 补“拆分证据写入 `tasks.md` 与契约、创建契约前完成拆分”，并声明 `SPEC-03-01` 不作为先例。 |
| AC-02 精确 head 前置 | §3.3、§4.1、§4.2、§5.1、§5.2、§5.3、§5.4 | §4.1 改为三个 gate 统一精确 head 口径：`requirements`/`design` 要求三个代码 checks `SUCCESS` 且 `delivery-gate` 为预期未就绪失败，`release` 要求四个必需 checks 全 `SUCCESS`；保留“禁止先批准、后修复”和 SPEC-03 反例；§4.2 补三个 gate 的精确 head 短 SHA；§3.3/§5.1 明确阶段 0 创建任务分支与 Draft PR 骨架，§5.4 改为 Dev 使用同一分支。 |
| AC-03 审批申请包 | §4.2、§5.0 | 保留六项固定内容与 12 行上限；补精确 head 短 SHA、5 分钟时效和全角色 80% 收口，80% 定义集中到 §5.0。 |
| AC-04 续作与停止 | §3.2、§5.0、§5.1、§6.3 | §5.0 集中定义 80% 收口、同 revision 续作（记录“续作原因”“上一会话完成到哪一步”）、revision 提升条件和两次无效停止；§3.2/§6.3 引用统一口径。 |
| AC-05 bridge 预检与收尾 | §3.2、§5.7、§6.1、§6.5、§11 | §6.1 改为“必须预检、失败不得分派”；§6.5 改为四行“现象/禁止/允许/记录”表，覆盖 `verification`、`merge-delivery`、远端删除超时、`cleanup-delivery` 后异常；§5.7 显式化禁止动作并引用 §6.5。 |
| AC-06 复盘数据与不虚构 | 附录 C、§7.2、§8、§13、§14 | 保留全部实测数字并把“bridge job 数”写为“13 个 bridge job”；新增数据来源口径，说明本 worktree 无法读取 `delivery.json`，以 `test-report.md` revision 13 和附录既有记录为准；保留 dry-run 与真实 GitHub 待经理执行的边界。 |

## 4. 实际验证

在 `/Users/apple/.codex/worktrees/MGR-06/caigou` 实际执行契约 `verification` 中的全部命令：

| # | 命令 | 结果 |
| --- | --- | --- |
| 1 | `test -s docs/development/MANAGER_PLAYBOOK.md` | 通过（输出 `PASS test -s`） |
| 2 | `rg -n '^## (1\|3\|4\|5\|6\|7\|14)\.\|^## 附录 C' ...` | 通过，命中 §1、§3、§4、§5、§6、§7、§14、附录 C |
| 3 | `rg -n '1\.5 人日\|20 个变更文件\|12 条\|30 分钟\|45 分钟\|60 分钟' ...` | 通过，上限与 job 时长均存在 |
| 4 | `rg -n '精确 head\|必需 checks\|先批准、后修复' ...` | 通过 |
| 5 | `rg -n '12 行\|5 分钟\|80%\|SHA-256 前 12 位' ...` | 通过 |
| 6 | `rg -n '同一 revision\|续作原因\|上一会话完成到哪一步\|连续两次修复无效' ...` | 通过 |
| 7 | `rg -n 'merge_reconciliation\|remote_method\|cleanup-delivery\|最后一步' ...` | 通过 |
| 8 | `rg -n '13 个 bridge job\|118 分钟\|13,533\|59\.7\|31\.5\|23\.9\|2\.9\|8 小时 54 分' ...` | 通过 |
| 9 | 链接存在性 Python 检查 | 通过，输出 `broken links: []`，退出码 0 |
| 10 | 否定部署表述 Python 检查 | 通过，输出 `affirmative deployment claims: []`，退出码 0 |
| 11 | `git diff --check` | 通过，无输出 |
| 12 | `git diff --stat` | 输出含 `MANAGER_PLAYBOOK.md` 与本报告；另含经理预先写入的 `manifest.toml` 修改（见 §2 说明） |

补充检查：

- `rg -n 'v1\.1' docs/development/MANAGER_PLAYBOOK.md` 仅剩 §14 历史勾选项“v1.1 增加……”一处，属预期保留。
- 全文无“已上线/已部署生产/已通知客户”等肯定表述。

## 5. 与设计的偏差

1. **`git diff --stat` 出现 `manifest.toml`**：设计 §7.2 期望只出现手册。实际差异来自经理分派时写入的
   `status = IN_DEVELOPMENT` 与新增 bridge job ID，早于本次 Dev 修改且不在 `allowed_paths` 内，Dev 未触碰该文件；
   按契约不得修改 manifest，故保留原状并在本报告说明。
2. **§6.5 原有两条附加行**：设计 §4.5 要求四行表。为避免丢失处置信息，四类异常严格按“禁止/允许/记录”三列呈现，
   原表中的“预算耗尽”“同一测试重复失败”两条改为表后一句交叉引用（指向 §5.0、§5.6、§11），规则本身未删除。
3. **§5.1 步骤由 9 步变为 10 步**：新增阶段 0 创建分支与 Draft PR 骨架的第 6 步，其余步骤顺延；无内容删除。

## 6. 残余风险与未解决问题

- **AC-02 执行口径**：手册采用设计批准的 gate 分阶段口径，`requirements`/`design` 阶段 `delivery-gate` 为
  预期未就绪失败。若用户后续要求字面“任一 gate 四 checks 全绿”，需另立 bridge 任务改造 `delivery-gate`；
  本任务未修改 workflow/bridge。
- **阶段 0 Draft PR 骨架的角色边界**：手册已写明经理只创建骨架、实现提交与 PR 状态维护仍归 Dev，但实际执行
  仍需经理遵守，`AGENTS.md` 未改动。
- **`delivery.json` 不可读**：附录 C 的逐 job 精确时长仍无法在本 worktree 现场复核；本次按要求以已入库
  `test-report.md` revision 13 与附录既有记录为准，未补造数据。
- **真实 CI/分支保护**：员工未验证真实 GitHub checks、分支保护或 PR，手册保持“待经理在真实仓库执行”的标注。
- **flaky 风险**：SPEC-03 的 2 次前端 CI 失败与 6 个 QA job 说明测试确定性仍是薄弱环节；本次规则只能降低复发
  概率，不能消除。

## 7. Revision 4 返工记录（TL 审查 F1～F8）

### 7.1 触发与范围

- TL 审查 [`code-review.md`](code-review.md) 对 v1.2 首版给出 `CHANGES_REQUESTED`，阻断项为 F1～F8；
  requirements Revision 2 与 design Revision 2 已获用户确认。
- 本次返工只修改 `docs/development/MANAGER_PLAYBOOK.md` 与本实现报告（均在 `allowed_paths` 内）；
  未修改需求、设计、审查、测试、发布、manifest、approvals、任务契约、workflow、bridge 或产品代码。
- 手册版本仍为 v1.2（尚未合并、无外部读者），在 v1.2 内修正，不升 v1.3。

### 7.2 F1～F8 映射

| 编号 | TL 问题 | 处置位置 | 具体改动 |
| --- | --- | --- | --- |
| F1 | §5.5 TL 审查要求精确 head 四 checks 全绿，`delivery-gate` 在 `IN_REVIEW` 必然失败 | §5.5 第 5、7 步 | 改为三个代码 checks `SUCCESS` 且 `delivery-gate` 为预期未就绪失败才可 `PASS`、进入 `IN_QA`；真实失败或未完成不得 `PASS` |
| F2 | §4.1/§4.2/§5.6 在请求 release 审批前要求四 checks 全绿，与 `delivery-gate` 状态机形成循环依赖 | §4.1、§4.2 第 4 项、§5.6 第 6 步、§7.2 | 请求审批前只要求三代码 checks + 预期未就绪失败；用户批准形成 `H2` 后才要求四 checks 全绿；§7.2 的 release 审批句同步 |
| F3 | §5.4 Dev 阶段把预期 `delivery-gate` 失败当作 CI 失败退回 Dev | §5.4 第 7～8 步 | 等待三个代码 checks；`delivery-gate` 预期未就绪失败不阻断进入 TL 审查，其他代码 checks 失败回 Dev |
| F4 | Draft PR 的 Ready 无唯一责任人与时点，`merge-delivery` 拒绝 Draft PR | §3.3、§5.1 第 6 步、§5.6 第 9 步、§5.7、§10、§13、§14 | 唯一时点：`H2` 四 checks 全绿后；唯一责任人：经理；该动作不产生 commit、不扩大审批；其他时点任何角色不得标记 Ready；§13 改为“已审批且已标记 Ready 的 PR” |
| F5 | §5.4 仍要求 Dev“创建 Draft PR”，与阶段 0 骨架重复 | §5.4 第 5 步 | 改为推送到阶段 0 分支并**更新既有 Draft PR**，不得重复创建 PR 或分支 |
| F6 | PR 同时叠加未合并的 v1.1，审批范围可能失真 | §4.2 第 3 项、§5.6 第 7 步 | release 申请包必须注明审批覆盖 PR 完整 diff（v1.1+v1.2）、`main` 尚无 v1.1 基线 |
| F7 | 附录 C 把不可读的 `delivery.json` 列为数据来源，口径自相矛盾 | 附录 C | 来源改为 v1.1 附录记录（`aef9176`）+ 测试报告 revision 13；写明 `delivery.json` 不可读、未现场复核；九项数字不删改 |
| F8 | §10 通用验收清单未区分阶段 | §10 | 按 `IN_REVIEW`/`IN_QA`（三代码 checks + 预期失败不算验收失败）与 release/合并阶段（`H1` 三代码 checks、`H2` 四 checks）分列，并核对 Ready 责任人与时点 |
| 审查建议 | §3.2 未写 `timeout_seconds` 1800～3600 的处置 | §3.2 | 补“默认 ≤1800；1800～3600 说明原因并写预计耗时；>3600 证明无法拆分” |

§14 的 v1.2 勾选项已按两阶段 checks 与 Ready 责任人重写；附录 C“v1.2 对策”中涉及审批前 checks 的一行
同步改为“三代码 checks + 预期未就绪失败”。

### 7.3 实际执行的验证

在 `/Users/apple/.codex/worktrees/MGR-06/caigou` 实际执行任务契约 `verification` 中的全部命令：

| # | 命令 | 结果 |
| --- | --- | --- |
| 1 | `test -s docs/development/MANAGER_PLAYBOOK.md` | 退出码 0，无输出 |
| 2 | `rg -n '^## (1\|3\|4\|5\|6\|7\|10\|13\|14)\.\|^## 附录 C' ...` | 命中 §1、§3、§4、§5、§6、§7、§10、§13、§14、附录 C |
| 3 | `rg -n '两阶段\|三个代码 checks\|预期未就绪失败' ...` | 均有命中 |
| 4 | `rg -n 'H2.*四个必需 checks\|四个必需 checks.*SUCCESS' ...` | 均有命中（均出现在 `H2`/合并时点） |
| 5 | `rg -n '标记 Ready\|更新既有 Draft PR\|不得重复创建' ...` | 均有命中 |
| 6 | `rg -n '1800\|3600\|无法拆分' ...` | 命中 §3.2 |
| 7 | `rg -n 'v1\.1\|v1\.2\|完整 diff\|审批覆盖' ...` | 均有命中 |
| 8 | `rg -n 'v1\.1 附录记录\|revision 13\|未现场复核\|delivery\.json' ...` | 均有命中（附录 C） |
| 9 | 链接存在性 Python 检查 | 输出 `broken links: []`，退出码 0 |
| 10 | 否定部署表述 Python 检查 | 输出 `affirmative deployment claims: []`，退出码 0 |
| 11 | `git diff --check` | 无输出 |

人工一致性核对：§4.1、§4.2、§5.1、§5.4、§5.5、§5.6、§5.7、§10、§13、§14 只出现“三代码 checks + `delivery-gate`
预期未就绪失败”和“`H2` 四 checks 全绿”两种口径；全文四 checks 表述均位于 `H2`/合并时点；Ready 的时点与责任人
唯一，并与 `merge-delivery` 拒绝 Draft PR 的行为一致；附录 C 明确未现场复核 `delivery.json`。

### 7.4 与设计的偏差

1. **§7.2 的 release 审批句**：design §3 目标结构把 §7 标为“保留”，§5 逐节清单未列 §7.2。但该句原文
   “`release` 审批必须基于精确 `H1` 上的四个成功 checks”与 F2 同源，若保留会让循环依赖继续存在。
   本次按两阶段口径改为“`H1` 三代码 checks 全绿 + `delivery-gate` 预期未就绪失败；`H2` 四 checks 全绿才合并”，
   属于消除同一矛盾的必要一致性修正，不放宽任何门禁。已在此如实记录。
2. **附录 C“v1.2 对策”行**：同上，把“审批前四 checks 全绿”改为“三代码 checks + 预期未就绪失败”，
   不涉及九项实测数字。

### 7.5 残余风险与未解决问题

- **`delivery-gate` 行为依赖 bridge 实现**：两阶段口径以当前 `delivery_gate.py` 为准；若未来改为 gate-aware
  模式，手册 §4.1、§7.2 必须同步更新，不能只改一处。
- **真实 CI/分支保护/PR 未验证**：员工只报告本地验证；真实 GitHub checks、分支保护与 PR 仍由经理在授权后执行。
- **`delivery.json` 不可读**：附录 C 未现场复核逐 job 精确时长，沿用 v1.1 附录记录与测试报告 revision 13。
- **PR 同时包含 v1.1 与 v1.2**：release 审批覆盖完整 diff；若用户要求拆分交付，需先合并 v1.1 并重新确认需求与审批。
- **flaky 风险仍在**：SPEC-03 的 2 次前端 CI 失败与 6 个 QA job 说明规则只能降低复发概率，不能消除。

## 8. Revision 5 返工记录（设计 Revision 3 / 复审 N1～N5）

### 8.1 触发与范围

- TL 复审 [`code-review.md`](code-review.md) Revision 2 对 Revision 4 给出 `CHANGES_REQUESTED`：
  N1（阻断）为审批前 `run-release-check` 的循环依赖，N2～N4 为快速路径、预期失败枚举和角色表述问题，
  N5 为经理侧可审计性缺口。
- 设计 [`design.md`](design.md) Revision 3 已由用户确认，给出 T0～T3 四时点与单向时序。
- 本次返工只修改 `docs/development/MANAGER_PLAYBOOK.md` 与本实现报告（均在 `allowed_paths` 内）；
  未修改需求、设计、审查、测试、发布、`manifest.toml`、`approvals.toml`、任务契约、workflow、bridge
  或产品代码，也未执行 Git 写操作、PR 操作或部署。
- 手册版本仍为 v1.2（尚未合并、无外部读者），在 v1.2 内修正，不升 v1.3。

### 8.2 N1～N4 映射

| 编号 | 复审问题 | 处置位置 | 具体改动 |
| --- | --- | --- | --- |
| N1 | §4.1 第一阶段要求审批前运行 `run-release-check`，形成“审批要求运行、运行要求已审批”的循环 | §4.1 表格、预期失败定义后的阶段语义段、§4.2 第 4 项、§5.6 第 6 步、§7.2 | 第一阶段改为“三个代码 checks `SUCCESS` + `delivery-gate` 预期未就绪失败”；审批前禁止运行 `run-release-check`，只允许只读 `delivery-gate` 诊断（附可执行命令）且不得声称其已通过；明确唯一顺序 `H2 → 四个必需 checks 全绿 → 经理标记 Ready → run-release-check → merge-delivery` |
| N1 同源 | `quality_gates` 由谁、依据什么置位 | §4.1 新增证据链段、§5.6 第 8 步 | 明确 `quality_gates.delivery_gate = passed` 是经理依据静态事实写入的**输入声明**，不是 `run-release-check` 的输出；由 `H2` 的 `delivery-gate` CI 与 Ready 后的 `run-release-check` 两次独立验证；禁止虚构 |
| N2 | §7.3 快速路径漏掉“经理标记 Ready”，`run-release-check` 在 Draft PR 上不可执行 | §7.3、§5.6 第 9 步、§5.7 合并前检查标题、§10 | 快速路径改为“`publish-stage` 生成 `H2` → 四个必需 checks 全绿 → 经理标记 Ready → `run-release-check` → `merge-delivery`”；§5.7 显式写出同一固定顺序 |
| N3 | “预期未就绪失败”只写 `pending`，未覆盖返工时常见的 `code_review=failed` | §4.1 预期失败定义、§10 | 改为“`quality_gates` 尚未全部 `passed`”，覆盖 `pending` 与“当前精确 head 已有对应角色通过结论的 `failed`”；同时列出哈希不匹配、脚本异常、契约解析失败、分支/PR 形状错误、基础设施失败等真实失败，禁止扩大解释 |
| N4 | §3.3 “PR 状态维护归 Dev”与经理独占 Draft→Ready 存在歧义 | §3.3、§14 | 改为“实现提交、PR 标题/正文维护归 Dev；Draft→Ready 状态转换只由经理在 `H2` 四 checks 全绿后执行”；§14 增加 N1～N4 关闭勾选项 |

N5 属经理侧审计记录（返工契约未入库），不在 Dev 的 `allowed_paths` 内，本次未修改；由经理按制度补充。

### 8.3 实际执行的验证

在 `/Users/apple/.codex/worktrees/MGR-06/caigou` 实际执行任务契约 `verification` 中的全部命令：

| # | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- |
| 1 | `test -s docs/development/MANAGER_PLAYBOOK.md` | 0 | 文件存在且非空 |
| 2 | `test -s docs/delivery/MGR-06/implementation.md` | 0 | 文件存在且非空 |
| 3 | `rg -n '^## 3\.' docs/development/MANAGER_PLAYBOOK.md` | 0 | 命中 `## 3. 任务编号、契约与分支` |
| 4 | `rg -n '^## 4\.' ...` | 0 | 命中 `## 4. 三个用户审批点` |
| 5 | `rg -n '^## 5\.' ...` | 0 | 命中 `## 5. 端到端流程` |
| 6 | `rg -n '^## 7\.' ...` | 0 | 命中 `## 7. 分支保护与合并` |
| 7 | `rg -n '^## 10\.' ...` | 0 | 命中 `## 10. 独立验收与 diff 审查` |
| 8 | `rg -n '^## 14\.' ...` | 0 | 命中 `## 14. 落地检查清单` |
| 9 | `rg -n 'run-release-check' ...` | 0 | 命中 §4.1、§4.2、§5.6、§5.7、§7.2、§7.3、§10、§14 |
| 10 | `rg -n '四个必需 checks' ...` | 0 | 命中 §3.3、§4.1 两阶段表与时序、§4.2、§5.6、§5.7、§7.2、§10、§14 |
| 11 | `rg -n '经理标记 Ready' ...` | 0 | 命中 §4.1、§4.2、§5.6、§5.7、§7.3、§10、§14 |
| 12 | `rg -n '尚未全部' ...` | 0 | 命中 §4.1 预期失败定义、§10、§14 |
| 13 | `rg -n 'code_review' ...` | 0 | 命中 §4.1 `code_review` 对应 TL `PASS` |
| 14 | `rg -n 'PR 标题/正文维护归 Dev' ...` | 0 | 命中 §3.3 |
| 15 | `rg -n 'Draft→Ready' ...` | 0 | 命中 §3.3、§14 |
| 16 | 链接存在性 Python 检查 | 0 | 输出 `broken links: []` |
| 17 | 否定部署表述 Python 检查 | 0 | 输出 `affirmative deployment claims: []` |
| 18 | `git diff --check` | 0 | 无输出 |
| 19 | `git diff --stat` | 0 | 输出 `MANAGER_PLAYBOOK.md`（103 行变更）与本报告（90 行变更），另有 `manifest.toml`（4 行，`updated_at` 与追加 bridge job ID，由经理写入，非 Dev 修改） |

人工时序与一致性核对：

- §4.1 第一阶段表格不再出现 `run-release-check`，只保留“三个代码 checks `SUCCESS` + `delivery-gate`
  预期未就绪失败”与只读 `delivery-gate` 诊断；审批前禁令写在同节阶段语义段（“审批前**禁止运行**
  `run-release-check`”），审批前无任何要求它通过的表述。
- §7.3 快速路径完整包含“四个必需 checks 全绿 → 经理标记 Ready → `run-release-check` → `merge-delivery`”，
  与 §4.1、§5.6 第 9 步、§5.7 完全一致。
- 预期失败枚举覆盖 `quality_gates` 尚未全部 `passed`，但保留哈希不匹配、脚本异常、契约解析失败、
  分支/PR 形状错误和基础设施失败等真实失败，未把任意 `delivery-gate` 错误当作预期。
- §3.3 不再把 Draft→Ready 归给 Dev；Dev 仅维护实现提交与 PR 标题/正文。
- 全文依赖方向单一：`H1` 三代码 checks + 预期失败 → 用户批准 → `H2` → 四 checks 全绿 → Ready →
  `run-release-check` → `merge-delivery`；不存在 A 要求 B、B 又要求 A 的审批循环。

### 8.4 与设计的偏差

无实质偏差。设计 §5 要求的 §3.3、§4.1、§4.2、§5.6、§5.7、§7.2、§7.3、§10、§14 均已按条目修改；
§4.1 中的只读 `delivery-gate` 诊断命令取自设计 §4.3 的 T0，属于同一口径的可执行化，不放宽任何门禁。
手册版本保持 v1.2，未升 v1.3。

`git diff --stat` 中出现的 `docs/delivery/MGR-06/manifest.toml` 是经理在分派本次 Dev 会话时写入的
`updated_at` 与 bridge job ID，属于经理编排元数据，不在 Dev 的 `allowed_paths` 内；Dev 未读取后修改该文件，
其内容与本次 Revision 5 修订无关。

### 8.5 残余风险与未解决问题

- **本地诊断依赖人工归类**：审批前 `delivery-gate` 诊断的每个 FAIL 是否属于预期集合仍需经理人工判断；
  §4.1 已给出白名单与真实失败清单，且 `H2` 的 `delivery-gate` CI 会再次独立校验。
- **`delivery-gate` 实现依赖**：两阶段口径以当前 `tools/agent_bridge/delivery_gate.py` 为准；若未来改为
  gate-aware 模式，§4.1、§5.6、§7.2/§7.3 必须同步更新。
- **真实 CI/分支保护/PR 未验证**：员工未运行 `run-release-check`、未执行任何 GitHub 或部署操作；真实
  checks、分支保护与 PR 仍由经理在授权后执行。
- **PR 同时包含 v1.1 与 v1.2**：`release` 审批覆盖完整 diff；若用户要求拆分交付，需先合并 v1.1 并重新确认。
- **flaky 风险仍在**：SPEC-03 的 2 次前端 CI 失败与 6 个 QA job 说明规则只能降低复发概率，不能消除。
