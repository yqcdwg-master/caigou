# MGR-06 经理手册 v1.2 代码审查报告

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 1 |
| Spec | MGR |
| 阶段 | 代码审查（review） |
| 角色 | TL（受开发经理管理） |
| 精确 head | `1898cb2a05d88d19bd2c5c942efb1b6fdeaf5afa` |
| Draft PR | #7（`task/MGR-06` → `main`） |
| 审查日期 | 2026-12-13 |
| 依据需求 | [`requirements.md`](requirements.md)（SHA-256 `15ff6c6343c59d66e11bf4f106356ae3c9f8821ce0cfd259a62b99fd900cd0f0`） |
| 依据设计 | [`design.md`](design.md)（SHA-256 `8d92bf8fc46f40bcfbcd640cf4bdb9b6163da25a74b1fe50ef7c826edb2076fa`） |

## 1. 审查结论

**结论：CHANGES_REQUESTED**

v1.2 的绝大部分内容已经落地：AC-01、AC-03、AC-04、AC-05、AC-06 的要求均可在手册中逐条核对，
三个用户审批点、产物哈希与 `H1 -> H2` 绑定、分支保护、四个必需 checks 和安全规则没有被放宽。
`delivery-gate` 在当前 `IN_REVIEW` 阶段的失败属于预期未就绪失败，不构成实现错误。

但手册内部存在阻断性矛盾，导致流程不可执行：

1. §4.1 已正确采用“gate 分阶段”口径，但 §5.4、§5.5、§5.6 又要求 Dev、TL 和发布审批前“四个 checks 全绿”。
   `delivery-gate` 只有在 manifest 进入 `RELEASE_APPROVED`/`MERGED` 且 release 已批准后才会通过，
   因此这些条款会让 Dev 永远无法进入 TL 审查、TL 永远无法进入 QA、发布审批申请永远无法发出。
2. Draft PR 的 Ready 状态没有责任人：手册同时禁止经理和 Dev 标记 Ready，而 `merge-delivery`
   明确拒绝 Draft PR，合并路径存在死锁。
3. §5.4 仍保留“Dev 创建 Draft PR”的旧动作，与阶段 0 创建 Draft PR 骨架、§5.4 第 2 步使用既有 PR 相矛盾。

因此 AC-02 判定为 `FAIL`，其余 AC 判定为 `PASS`；在修复上述矛盾前不得进入 QA 或请求 `批准上线`。

## 2. 审查范围与精确 head

- PR：#7，标题 `docs(manager): optimize delivery playbook (MGR-06)`，状态 `OPEN`、`isDraft=true`、
  `mergeable=MERGEABLE`，base `main`，head `1898cb2a05d88d19bd2c5c942efb1b6fdeaf5afa`。
- 审查对象：`git diff main...1898cb2` 的实际 diff，而不是员工报告或 CI 结论。
- diff 文件（7 个，1065 insertions / 45 deletions）：

```text
A docs/delivery/MGR-06/approvals.toml
A docs/delivery/MGR-06/design.md
A docs/delivery/MGR-06/implementation.md
A docs/delivery/MGR-06/manifest.toml
A docs/delivery/MGR-06/requirements.md
M docs/development/MANAGER_PLAYBOOK.md
A docs/tasks/MGR-06-playbook-efficiency.md
```

- `MANAGER_PLAYBOOK.md` 的 diff 为 303 insertions / 45 deletions；Dev 实现提交
  `cd67311 docs(manager): apply playbook v1.2` 只改 `MANAGER_PLAYBOOK.md` 与
  [`implementation.md`](implementation.md)（该提交合计 168 insertions / 44 deletions，其中手册为 125 行变更）。
- 工作区中 `docs/delivery/MGR-06/manifest.toml` 存在未提交改动（`updated_at` 与新增 bridge job ID）。
  这是经理维护的编排元数据，不属于 Dev 实现改动，本次按精确 head 审查，不将其计入 Dev 范围。
- 基线提示：`main` 上的手册仍是 v1.0；本分支包含用户提交 `aef9176`
  （v1.1 优化），该提交不是 `main` 的祖先。因此 PR #7 对 `main` 的实际 diff 同时包含 v1.1 与 v1.2。
  该事实不影响对最终内容的 AC 核对，但影响审批与发布范围的表述，见 §6 F6。

CI 状态（PR #7 精确 head）：

| Check | 状态 | 用时 | 说明 |
| --- | --- | --- | --- |
| `backend` | `SUCCESS` | 1m25s | — |
| `frontend` | `SUCCESS` | 1m26s | — |
| `agent-bridge` | `SUCCESS` | 16s | — |
| `delivery-gate` | `FAILURE` | 4s | 预期未就绪失败 |

`delivery-gate` 失败原因取自 run `49051045709` 日志：`manifest:status: status=IN_REVIEW`、
`quality_gate:{code_review,tests,delivery_gate}: pending`、缺少 `code-review.md`/`test-report.md`/`release.md`、
`gate:release: 缺少 release 事件`。这些正是 §4.1 所述“仅因 manifest 未到 release-ready、材料或前序 gate 未齐”
的预期失败，不是 release 阶段失败，也不应据此单独判定实现错误。

## 3. AC-01～AC-06 逐条核查

| AC | 结论 | 主要证据 |
| --- | --- | --- |
| AC-01 任务切片上限 | PASS | §1.1 上限表、§3.1 五项拆分触发与“先开工再补拆”禁令 |
| AC-02 审批前精确 head 检查 | FAIL | §4.1 正确分阶段，但 §5.4/§5.5/§5.6 又要求非 release 阶段四 checks 全绿，且 release 前置条件在 H1 上不可满足 |
| AC-03 审批申请包 | PASS | §4.2 六项、12 行、5 分钟、§5.0 全角色 80% 收口 |
| AC-04 同 revision 续作与两次停止 | PASS | §5.0 三条规则集中，§3.2/§6.3 引用一致 |
| AC-05 bridge 预检与收尾恢复 | PASS | §6.5 四行“禁止/允许/记录”表，§3.2/§6.1/§5.7/§11 配套 |
| AC-06 复盘数据与不虚构 | PASS | 附录 C 九项数据齐全，否定表述检查为空，`release_mode = dry-run` |

### AC-01 PASS

- 上限同时存在：1.5 人日、20 个变更文件、12 条 AC、1 个垂直切片（`MANAGER_PLAYBOOK.md:37`）；
  30 分钟目标、45 分钟预警、60 分钟硬上限（`:38`）。
- 五项拆分触发条件完整（`:80-86`），并明确“必须在创建契约前拆分，不得先开工再补拆”（`:88`）。
- “一任务、一分支、一 PR、一交付目录”与禁止共用（`:90`）；历史 `SPEC-03-01` 明确只作验证记录、
  不作先例（`:78`、`:90`）。

### AC-02 FAIL

- 正确部分：§4.1 对三个 gate 采用分阶段口径，`requirements`/`design` 要求三个代码 checks 为 `SUCCESS`
  且 `delivery-gate` 为预期的未就绪失败（`:161-170`）；`release` 才要求四 checks 全绿（`:165`）。
  §5.2 与 §5.3 也只引用 §4.1，没有重复错误口径（`:242`、`:267`）。
- 失败原因一：§5.4 第 7 步仍写“等待当前 PR head 上的四个必需 checks 结果；CI 失败先回 Dev 修复”（`:294`），
  第 8 步写“实现和 CI 均通过后”才进入 `IN_REVIEW`（`:295`）。Dev 阶段 `delivery-gate` 必然失败，
  按字面会把预期的 `delivery-gate` 失败当作 CI 失败退回 Dev，Dev 永远无法进入 TL 审查。
- 失败原因二：§5.5 第 5 步写“精确 head 的 CI 失败或未完成时，不得给出 `PASS`”（`:313`），
  第 7 步写“精确 head 的四个 checks 全部成功，才能进入 QA”（`:316`）。TL 审查发生在 `IN_REVIEW`，
  `delivery-gate` 此时不可能 `SUCCESS`，TL 永远无法给出 `PASS` 或进入 `IN_QA`。
- 失败原因三：§5.6 第 6 步要求“四个必需 checks 必须全部 `SUCCESS`”后才请求发布审批（`:339`）；
  §4.1 release 行要求在 `H1` 上四 checks 全绿（`:165`），§4.2 第 4 项要求发布申请包列出四 checks 均
  `SUCCESS`（`:184`）。但 `delivery-gate` 要求 manifest 已是 `RELEASE_APPROVED`/`MERGED` 且 release 事件已批准
  （[`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `:37-38`、`:209-211`、`:255-270`），
  而 release 审批正是用户在 §5.6 第 7 步收到申请后才作出、并在第 8 步写入 `H2`（`:340-348`）。
  因此发布审批前 `delivery-gate` 不可能通过，形成循环依赖；`H1` 上四 checks 全绿不可满足。
- 反例保留本身是合格的：2 次 `frontend` CI 失败、1 次 `release` 审批失效（`:175`）。问题不在反例，
  而在上述条款把“release 后才可能全绿”的 check 提前到 release 前和 TL 阶段。

### AC-03 PASS

- 12 行上限（`:179`）与六项固定内容（`:181-187`）同时存在。
- 三个 gate 均附精确 head 短 SHA、release 另附 `H1` 短 SHA（`:182`）。
- 5 分钟时效（`:189`）与全角色 80% 收口（`:189-190`、`:203-204`）同时存在。
- 说明：第 4 项“release gate 列出四个 checks 均为 `SUCCESS`”（`:184`）与 AC-02 的 §5.6 问题同源，
  属于“发布审批前不可如实填写”的执行问题，已归入 §6 F2；AC-03 的结构要求本身已落地。

### AC-04 PASS

- §5.0 集中定义 80% 收口（`:203-204`）、同 revision 续作（`:205-207`）、revision 提升条件（`:208`）、
  两次无效停止（`:209-210`）。
- §3.2 明确同 revision 续作与“续作原因”“上一会话完成到哪一步”（`:101-103`）；§6.3 的 `FAILED` 处理
  与“同一错误现象连续两次”禁令一致（`:451-457`）；§11 异常表补充“员工预算在写证据前耗尽”的处置（`:611`）。
- 三条规则互不矛盾：同 revision 续作只在范围、AC、允许路径、技术边界均未变化时适用；任一变化提升 revision；
  两次无效停止是失败处理边界，不构成无限续作许可。

### AC-05 PASS

- §6.5 四行表覆盖 `verification` 语法、`merge-delivery` 非零、远端删除超时、`cleanup-delivery` 后异常，
  每行均有“禁止 / 允许 / 记录”三列（`:480-485`）。
- 分派前用 bridge 同一解析器预检、禁止 `!`/复杂管道/重定向、否定断言改用 `python3 -c` 或 `test`
  （§3.2 `:104-105`、§6.1 `:408-409`）。
- `merge-delivery` 非零先核对 PR 状态、已 `MERGED` 只补记录并写 `merge_reconciliation`，
  PR 仍 `OPEN` 才排查（§5.7 `:388-390`、§6.5 `:483`、§11 `:615`）。
- 远端删除超时改用 `gh api` 并记录 `remote_method`（§5.7 `:391-392`、§6.5 `:484`）。
- `cleanup-delivery` 为最后一步、清理后不再运行 `delivery-status`、审计用清理前快照与
  `delivery.json`（§5.7 `:393-396`、§6.5 `:485`、§11 `:616`）。未发现“重试 merge”或“清理后继续查状态”的许可。

### AC-06 PASS

- 附录 C 保留九项数据：13 个 bridge job、约 118 分钟、约 73 文件/13,533 行、
  Dev 59.7/QA 31.5/TL 23.9/PM 2.9 分钟、1 次并发缺陷返工、2 次前端 CI 失败、6 个 QA job、
  1 次 `release` 审批失效、约 8 小时 54 分等待（`:771-779`）。
- 与 [`test-report.md`](../SPEC-03-01/test-report.md) revision 13 的 CI 失败、测试修复、release 失效事实一致；
  其余 job 数与时长与分支内 v1.1 附录记录（`aef9176`）一致，未发现新增或美化数字。
- 否定部署表述检查输出为空（见 §8）；`release_mode` 固定 `dry-run`（§8 `:540`、§13 `:632-649`）。
- 真实 GitHub 能力仍标注为待经理执行（§7.2 `:517-518`、§14 `:664`、`:672-673`）。

## 4. 角色边界、审批与安全检查

- 三个用户审批点未改变：仍为 `requirements`、`design`、`release`，绑定产物与授权下一步与 v1.0 一致
  （§4 `:134-140`）。没有新增或删除审批点。
- 产物哈希与 `H1 -> H2` 绑定未放宽：§4 `:149-152`、§4.1 `:172-174`、§5.6 `:341-351`、§5.7 `:357-366`、
  §9 `:546-575` 仍要求审批绑定哈希、release 绑定 `H1`、`H2` 仅允许 `approvals.toml`/`manifest.toml` 元数据提交。
- 分支保护与必需 checks 未放宽：§7.1 `:493-499` 仍为 `main` 只能经 PR、四个必需 checks、`strict=true`、
  禁止直推/强推/删除；§7.2 仍要求经理在真实仓库执行 `protect-main`。
- 安全规则未放宽：§12 `:623-630` 仍禁止 `rm -rf`、force push、直推 `main`、提交 `.env`/令牌/`.agent-bridge/`，
  浏览器令牌仍限定 `sessionStorage`，Dex 静态用户仍限本地。
- 路径边界：`git diff --name-status main...HEAD` 只出现 `docs/delivery/MGR-06/*`、
  `docs/development/MANAGER_PLAYBOOK.md` 和 `docs/tasks/MGR-06-playbook-efficiency.md`；没有 `backend/`、
  `frontend/`、`.github/`、`tools/agent_bridge/` 或迁移改动。Dev 提交 `cd67311` 只改手册与实现报告。
- 既有审批记录：`approvals.toml` 的 `requirements` 与 `design` 事件哈希与 §1 列出的 SHA-256 一致；
  本次审查未修改该文件。
- 结论：未发现以“效率优化”为名放宽审批、门禁、分支保护或安全规则。当前问题是条款内部矛盾，
  不是治理门禁被绕过。

## 5. 一致性与可执行性检查

已核对 §4.1 的分阶段语义在各章节的表述：

| 位置 | 表述 | 与 §4.1 是否一致 |
| --- | --- | --- |
| §5.1 阶段 0 `:215-225` | 只做立项、分支/Draft PR 骨架和预检，不要求四 checks 全绿 | 一致 |
| §5.2 PM 需求 `:242` | 请求 `确认需求` 前按 §4.1 检查 | 一致 |
| §5.3 TL 方案 `:267` | 请求 `确认技术方案` 前按 §4.1 检查 | 一致 |
| §5.4 Dev 实现 `:294-295` | 等待“四个必需 checks 结果”，CI 失败回 Dev | **不一致** |
| §5.5 TL 审查 `:313`、`:316` | 精确 head 的 CI 失败不得 `PASS`；四 checks 全成功才能进 QA | **不一致** |
| §5.6 QA/发布 `:339` | 四 checks 全 `SUCCESS` 后才请求发布审批 | **不一致** |
| §5.6 发布后 `:348-349` | `H2` 推送后等待四个 checks，失败则重新审批 | 一致（这是四 checks 全绿的正确时点） |
| §5.7 合并前 `:357-366` | 合并前四 checks 全部通过 | 一致（发生在 `H2` 之后） |

其他一致性问题：

- **Draft PR 重复创建**：§5.4 第 2 步要求使用阶段 0 已创建的 Draft PR（`:278-279`），但第 5 步仍写
  “创建 Draft PR”（`:283`）。
- **Draft PR 无法合并**：§3.3 与 §5.1 禁止经理标记 Ready（`:115`、`:221`），§5.4 禁止 Dev 标记 Ready（`:286`），
  而 `merge-delivery` 对 Draft PR 直接报错“PR 仍为 Draft，不能合并”
  （[`publish.py`](../../../tools/agent_bridge/publish.py) `:546-547`）；§5.7 与 §13 未指定谁在何时标记 Ready。
  §13 甚至写“将已审批的 Draft PR squash merge”（`:636`），与实际工具行为不符。
- **通用验收清单**：§10 写“CI 检查是否全部通过（四个 checks）”（`:593`），未区分 `IN_REVIEW` 阶段
  `delivery-gate` 的预期失败；属于同一类表述问题，建议限定为“release/合并阶段”。
- **链接**：手册链接检查输出 `broken links: []`，退出码 0；附录 C 的
  `../delivery/SPEC-03-01/test-report.md` 可解析。
- **表格**：§1.1、§4、§6.5、附录 C 等 Markdown 表格行列完整，未发现缺列或错位。
- **章节引用**：§3.1、§4.1、§4.2、§5.0、§5.1、§5.6、§5.7、§6.3、§6.5、§11、§14、附录 A 均存在。
- **命令**：设计 §7.2 列出的静态/关键词/链接/否定表述/`git diff --check` 命令均可执行（见 §8）；
  附录 A 的 heredoc 是人工运维命令，不属于契约 `verification`，无 bridge 解析问题。
- **轻微歧义（非阻断）**：§3.2 写 `timeout_seconds` 默认不超过 1800、超过 3600 必须证明无法拆分，
  1801～3600 的处置未写明；建议补一句“1800～3600 需说明原因”。

## 6. 发现

### F1（阻断）TL 审查阶段错误要求四 checks 全绿

- 位置：`docs/development/MANAGER_PLAYBOOK.md:313`、`:316`
- 现象：§5.5 第 5 步要求精确 head 的 CI 失败时不得 `PASS`；第 7 步要求“四个 checks 全部成功”才能进入 QA。
- 影响：TL 审查发生在 `IN_REVIEW`，此时 `delivery-gate` 因 manifest 未到 `RELEASE_APPROVED`、release 未批准
  必然失败（[`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `:37-38`、`:209-211`）。
  按字面执行，TL 永远无法给出 `PASS`，流程无法进入 QA。
- 建议：改为“三个代码 checks（`backend`、`frontend`、`agent-bridge`）`SUCCESS`，且 `delivery-gate` 为
  §4.1 定义的预期未就绪失败”；明确 `delivery-gate` 不是 TL 阶段的门禁。

### F2（阻断）发布审批前要求四 checks 全绿，形成循环依赖

- 位置：`docs/development/MANAGER_PLAYBOOK.md:165`、`:184`、`:339`
- 现象：§4.1 release 行要求在 `H1` 上四 checks 全绿；§4.2 第 4 项要求发布申请包列出四 checks 均 `SUCCESS`；
  §5.6 第 6 步要求在请求发布审批前四 checks 全 `SUCCESS`。
- 影响：`delivery-gate` 要求 manifest 为 `RELEASE_APPROVED`/`MERGED` 且 release 事件已批准
  （[`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `:37-38`、`:209-211`、`:255-270`），
  而 release 审批由用户在看到申请后才作出，并在 `H2` 才落盘（§5.6 `:340-348`）。因此发布审批前
  `delivery-gate` 不可能通过，`H1` 上四 checks 全绿不可满足，申请包也无法如实填写。
- 建议：把发布前置条件改为“`H1` 上三个代码 checks `SUCCESS` + `delivery-gate` 预期未就绪失败”；
  `H2` 推送后再要求四个 checks 全 `SUCCESS` 才允许合并（§5.6 `:348-349` 与 §5.7 `:361` 已体现该时点）。
  该修正涉及已批准的 `design.md` §4.2 release 行，建议经理在返工时由 TL 同步修订设计口径并重新确认，
  不得只在手册中静默改写。

### F3（阻断/高）Dev 阶段把预期 `delivery-gate` 失败当作 CI 失败回退

- 位置：`docs/development/MANAGER_PLAYBOOK.md:294-295`
- 现象：§5.4 第 7 步要求等待“四个必需 checks 结果”，CI 失败先回 Dev；第 8 步要求“实现和 CI 均通过”才进入
  `IN_REVIEW`。
- 影响：Dev 阶段 `delivery-gate` 必然失败，按字面 Dev 会被反复退回，无法进入 TL 审查；与 §4.1 的分阶段
  口径冲突。
- 建议：改为“等待三个代码 checks；`delivery-gate` 的预期未就绪失败不阻断进入 TL 审查”；第 8 步改为
  “实现和三个代码 checks 通过后”。

### F4（高）Draft PR 的 Ready 状态无责任人，合并路径死锁

- 位置：`docs/development/MANAGER_PLAYBOOK.md:115`、`:221`、`:286`、`:636`；
  [`publish.py`](../../../tools/agent_bridge/publish.py) `:546-547`
- 现象：§3.3/§5.1 禁止经理“标记 Ready”，§5.4 禁止 Dev“自行标记 Ready”，§5.7/§13 未指定 Ready 的转换责任；
  §13 却要求把“已审批的 Draft PR”直接 squash merge。实际 `merge-delivery` 对 Draft PR 直接报错。
- 影响：手册没有给出把 PR 从 Draft 转为 Ready 的合法动作和执行者，合并路径不可执行；若严格执行禁令，
  PR 永远保持 Draft，`merge-delivery` 永远失败。
- 建议：明确一个受控的 Ready 转换点，例如“release 审批记录并推送 `H2`、四个 checks 全绿后，由经理执行
  Ready 转换（仅状态变更，不改代码）”，或“由 Dev 在经理指令下转换”；同步修订 §13 的“已审批的 Draft PR”
  表述，避免暗示 Draft 可直接合并。若选择经理转换，应调整 §3.3/§5.1 的禁令措辞，区分阶段 0 与发布阶段。

### F5（中）§5.4 仍要求 Dev 创建 Draft PR

- 位置：`docs/development/MANAGER_PLAYBOOK.md:283`（对照 `:221`、`:278-279`）
- 现象：阶段 0 已由经理创建 Draft PR 骨架，§5.4 第 2 步也要求使用既有分支和 PR，但第 5 步仍写“创建 Draft PR”。
- 影响：Dev 可能重复创建 PR 或误以为需要新建分支，造成交付物与 PR 编号不一致。
- 建议：改为“推送到阶段 0 已创建的 `task/<TASK-ID>` 分支，并更新既有 Draft PR 的标题/正文”。

### F6（中，流程）PR #7 叠加了未合并的 v1.1 提交

- 位置：分支与 PR 基线，不是手册正文。
- 现象：`main` 上的手册为 v1.0；`task/MGR-06` 的父提交包含用户提交 `aef9176`（v1.1 优化），
  `aef9176` 不是 `main` 的祖先；PR #7 base 为 `main`，因此实际 diff 同时包含 v1.1 与 v1.2。
  `requirements.md`/`design.md` 把 v1.1 描述为既有基线，`implementation.md` 也写“从 v1.1 升至 v1.2”。
- 影响：PR #7 实际交付的范围大于 MGR-06 设计所述的“v1.2 定点修改”；发布审批绑定的 `H1` 将覆盖
  v1.1+v1.2 的全部内容，但交付文档没有明确记录这一点，审计时可能误判审批范围。
- 建议：优先把 v1.1 合并到 `main` 后将本分支 rebase/重建；若必须同 PR 交付，由经理在 `manifest.toml`
  或交付记录中明确“MGR-06 PR 同时包含 v1.1 与 v1.2”，并在发布审批申请包中说明 `H1` 覆盖两份手册改动。
  该项不影响 AC 内容判定，但影响审批与发布范围的可审计性。

### F7（低）附录 C 数据来源表述自相矛盾

- 位置：`docs/development/MANAGER_PLAYBOOK.md:764-769`
- 现象：第一段把 `.agent-bridge/deliveries/SPEC-03-01/delivery.json` 列为“数据来源”，紧接着又说明该文件
  在本 worktree 不可读；“本附录既有记录”在 `main` 上并不存在（v1.0 无附录 C，记录来自 v1.1 分支）。
- 影响：读者可能误以为数据已从 `delivery.json` 现场复核，或误以为 `main` 已有附录 C。
- 建议：改为“数据来自 v1.1 附录记录与 `test-report.md` revision 13；`delivery.json` 在本 worktree 不可读，
  逐 job 精确时长待经理在可访问环境补充核对”。

### F8（低）§10 通用验收清单未区分阶段

- 位置：`docs/development/MANAGER_PLAYBOOK.md:593`
- 现象：验收清单写“CI 检查是否全部通过（四个 checks）”，未说明这是 release/合并阶段的要求。
- 影响：在 TL/QA 早期阶段会被误读为 `delivery-gate` 也必须通过，放大 F1/F2/F3 的矛盾。
- 建议：改为“在 release/合并阶段，四个 checks 是否全部通过；在 `IN_REVIEW`/`IN_QA` 阶段，
  `delivery-gate` 的预期未就绪失败不视为验收失败”。

## 7. 残余风险与审查意见

- 即使按 F1～F3 修正文案，`delivery-gate` 的分阶段行为仍依赖 bridge 实现；未来若改造
  `delivery-gate` 的 gate-aware 模式，手册 §4.1 必须同步更新，不能只改一处。
- SPEC-03 的逐 job 精确时长无法在本 worktree 用 `delivery.json` 复核；附录 C 依赖 `test-report.md`
  revision 13 与 v1.1 记录，若后续发现数字差异，应由经理在可访问 bridge 数据的环境补证。
- SPEC-03 的 flaky 风险仍在；精确 head、80% 收口和两次无效停止只能降低复发概率，不能消除。
- 真实 GitHub 分支保护、PR 与 CI 只能由经理在授权后验证；员工未声称已验证真实仓库。
- PR #7 同时包含 v1.1 与 v1.2（F6），发布审批前必须明确审批覆盖面。
- 未发现其他未解决项；`delivery-gate` 当前失败已核对为预期未就绪失败，不作为 release 阶段失败。
- 审查意见：先修复 F1～F5 的手册内部矛盾（F2 需同步设计口径），再由 Dev 重新提交并请求复审；
  复审时重点核对 §5.4/§5.5/§5.6 是否已统一为“代码 checks + `delivery-gate` 预期失败 / `H2` 后四 checks 全绿”
  两种时点，以及 Draft PR Ready 转换是否有唯一责任人。

## 8. 实际执行的验证

| # | 命令 | 退出码 | 输出摘要 |
| --- | --- | --- | --- |
| 1 | `git rev-parse HEAD` | 0 | `1898cb2a05d88d19bd2c5c942efb1b6fdeaf5afa` |
| 2 | `git diff --stat main...HEAD` | 0 | 7 文件，1065 insertions，45 deletions |
| 3 | `git diff --name-status main...HEAD` | 0 | 仅交付文档、手册与任务契约 |
| 4 | `gh pr view 7 --json ...` | 0 | base `main`、head `1898cb2`、`isDraft=true`、`MERGEABLE` |
| 5 | `gh pr checks 7` | 0 | `backend` pass、`frontend` pass、`agent-bridge` pass、`delivery-gate` fail |
| 6 | `gh run view 49051045709 --log-failed` | 0 | `status=IN_REVIEW`、quality gates pending、缺少三份材料与 release 事件 |
| 7 | `python3 -c` 计算 requirements/design SHA-256 | 0 | 与 §1 列出的哈希一致 |
| 8 | 手册链接检查（Python） | 0 | `broken links: []` |
| 9 | 手册否定部署表述检查（Python） | 0 | `affirmative deployment claims: []` |
| 10 | `git diff --check` | 0 | 无输出 |
| 11 | `rg` 关键词检查 AC-01～AC-06 | 0 | 上限、精确 head、12 行/5 分钟/80%、同 revision/续作、四类 bridge 异常、附录 C 数据均有命中 |
| 12 | `git show --stat cd67311` | 0 | 仅 `MANAGER_PLAYBOOK.md` 与 `implementation.md` |
| 13 | `git merge-base --is-ancestor aef9176 main` | 1 | `aef9176` 不是 `main` 的祖先（F6 证据） |
| 14 | 阅读 `delivery_gate.py`、`publish.py` 相关行 | 0 | 确认 gate 的 `RELEASE_APPROVED`/`MERGED` 条件与 Draft PR 拒合并行为 |

本报告自身的元数据验证（全部实际执行）：

| # | 命令 | 退出码 | 输出摘要 |
| --- | --- | --- | --- |
| 15 | `test -s docs/delivery/MGR-06/code-review.md` | 0 | 文件存在且非空，无输出 |
| 16 | `rg -n '^## ' docs/delivery/MGR-06/code-review.md` | 0 | 输出 §1～§8 共 8 个二级标题 |
| 17 | `rg -n '结论：(PASS|CHANGES_REQUESTED)' docs/delivery/MGR-06/code-review.md` | 0 | 命中 `**结论：CHANGES_REQUESTED**` |
| 18 | `rg -n '1898cb2|精确 head|delivery-gate|预期' docs/delivery/MGR-06/code-review.md` | 0 | 均有命中 |
| 19 | 本报告链接检查（Python） | 0 | `broken links: []` |
| 20 | `git diff --check` | 0 | 无输出 |
