# MGR-06 经理手册 v1.2 代码审查报告（Revision 2 复审）

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 2 |
| Spec | MGR |
| 阶段 | 代码审查（review） |
| 角色 | TL（受开发经理管理） |
| 精确 head | `01bfee652e10749fa16f91fe7ffa7adb5f06cd65` |
| Draft PR | #7（`task/MGR-06` → `main`） |
| 审查日期 | 2026-12-13 |
| 依据需求 | [`requirements.md`](requirements.md)（Revision 2，SHA-256 `2ed550824ecf2a4b06e724c77ac7089764384c65415af46ee577729f4e62f7ba`） |
| 依据设计 | [`design.md`](design.md)（Revision 2，SHA-256 `abe26f34db6656177eca2ffbefdf78a0c7a462f5ab54d8d212a998ff23c31611`） |
| 依据实现 | [`implementation.md`](implementation.md)（Dev Revision 4） |
| 复审对象 | F1～F8 返工后的 [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) v1.2 实际 diff |

## 1. 审查结论

**结论：CHANGES_REQUESTED**

Revision 4 已把非 release 阶段的 checks 口径统一为“三个代码 checks `SUCCESS` + `delivery-gate` 预期未就绪失败”，
并在 `H2` 后要求四个必需 checks 全绿；F1、F3～F8 已关闭。F2 的“请求 release 审批前四 checks 全绿”字面表述虽已删除，
但 release 审批仍因 N1 的 `run-release-check` 前置而不可执行，按功能口径记为 NOT CLOSED。
Dev 只修改手册与实现报告，审批、分支保护、checks、dry-run 与安全规则没有被放宽。
`delivery-gate` 在 `IN_DEVELOPMENT` 上的失败属于本阶段的预期未就绪失败，本身不作为阻断项。

但返工在 release 门禁时序上引入了新的循环依赖：§4.1 要求**请求 `release` 审批前**运行 `run-release-check`，
而该命令只有在 release 已批准、`H2` 已形成、四个 checks 全绿且 PR 非 Draft 时才可能通过。
按手册字面执行，`release` 审批申请永远无法发出。该问题使 AC-02 不通过，必须修复后再复审。

另有两处需要在同一返工内修正的一致性问题：§7.3 的快速合并路径漏掉“标记 Ready”步骤，
以及“预期未就绪失败”的定义只写了 `quality_gates` 为 `pending`，未覆盖本次实际出现的 `code_review=failed`。

## 2. 审查范围与精确 head

- PR：#7，标题 `docs(manager): optimize delivery playbook (MGR-06)`，状态 `OPEN`、`isDraft=true`、
  `mergeable=MERGEABLE`，base `main`，head `01bfee652e10749fa16f91fe7ffa7adb5f06cd65`。
- 审查对象：`git diff main...01bfee6` 的实际 diff，而不是 Dev 报告或 CI 结论。
- PR diff（8 个文件，1688 insertions / 49 deletions）：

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

- Dev 返工提交 `9c42ec8 docs(manager): rework playbook staged gates` 只改
  `docs/development/MANAGER_PLAYBOOK.md`（103 行变更）与 [`implementation.md`](implementation.md)（+80），
  符合设计 §5“只修改手册”和 §7.2“返工任务另允许 `implementation.md`”的范围。
- head 提交 `01bfee6 chore(manager): record MGR-06 dev rework stage` 只改
  `docs/delivery/MGR-06/manifest.toml`，属于经理编排元数据，不是 Dev 产出。
- 工作区中 `docs/delivery/MGR-06/manifest.toml` 仍有未提交改动（`status=IN_REVIEW`、追加 bridge job ID），
  由经理维护；本次按精确 head 审查，不将其计入 Dev 范围。
- 基线提示：`main` 上的手册仍是 v1.0；`aef9176`（v1.1）不是 `main` 的祖先。PR #7 的实际 diff
  同时包含 v1.1 与 v1.2，`release` 审批将覆盖完整 diff。手册 §4.2 第 3 项与 §5.6 第 7 步已如实写明。

CI 状态（PR #7 精确 head `01bfee6`，本次实际读取）：

| Check | 当前状态 | 用时 | 说明 |
| --- | --- | --- | --- |
| `backend` | `SUCCESS` | 1m18s | run `49058836357` |
| `frontend` | `SUCCESS` | 1m8s | run `49058836405`；经理报告首次同 head 因既有 `FxRatesPage.test.tsx` teardown 后异步报错失败，重跑后成功；本次 diff 不含前端文件 |
| `agent-bridge` | `SUCCESS` | 25s | run `49058836663` |
| `delivery-gate` | `FAILURE` | 6s | run `49058836377`，预期未就绪失败 |

`delivery-gate` 失败项来自 run `49058836377` 日志：`manifest:status: status=IN_DEVELOPMENT`、
`quality_gate:code_review=failed`、`quality_gate:tests=pending`、`quality_gate:delivery_gate=pending`、
`material:test-report.md/release.md 缺失`、`gate:release 缺少 release 事件`、`release:commit 缺少 approved release 事件`。
这些属于 release-ready 之前的状态，不构成实现错误；但 `code_review=failed` 与手册定义的对应关系见 §8 N3。

## 3. AC-01～AC-06 逐条核查

| AC | 结论 | 主要证据 |
| --- | --- | --- |
| AC-01 任务切片上限 | PASS | §1.1 上限表（`:37-47`）、§3.1 五项拆分触发与“先开工再补拆”禁令（`:80-90`） |
| AC-02 两阶段审批前置 | FAIL | §4.1 两阶段表与 Ready 规则已落地，但 `release` 审批前要求 `run-release-check`，该命令在审批前不可通过（§6、N1） |
| AC-03 审批申请包 | PASS | §4.2 六项、12 行、5 分钟、§5.0 全角色 80% 收口（`:186-200`、`:204-220`） |
| AC-04 同 revision 续作与两次停止 | PASS | §5.0 三条规则集中（`:212-219`），§3.2/§6.3 引用一致 |
| AC-05 bridge 预检与收尾恢复 | PASS | §6.5 四行“禁止/允许/记录”表（`:498-507`），§3.2/§6.1/§5.7/§11 配套 |
| AC-06 复盘数据与不虚构 | PASS | 附录 C 九项数据齐全（`:796-804`），来源口径已修正（`:791-794`），否定表述检查为空 |

### AC-01 PASS

- 上限同时存在：1.5 人日、20 个变更文件、12 条 AC、1 个垂直切片（`:37`）；
  30 分钟目标、45 分钟预警、60 分钟硬上限（`:38`）。
- 五项拆分触发条件完整（`:80-86`），并明确“必须在创建契约前拆分，不得先开工再补拆”（`:88`）。
- “一任务、一分支、一 PR、一交付目录”与禁止共用（`:90`）；`SPEC-03-01` 只作验证记录、不作先例
  （`:78`、`:90`）。

### AC-02 FAIL

- 已落地部分：§4.1 两阶段表明确请求 `requirements`/`design`/`release` 审批前只要求三个代码 checks
  `SUCCESS` 且 `delivery-gate` 为预期未就绪失败（`:163-166`）；`H2` 后才要求四 checks 全绿（`:166`）。
  §4.2 第 4 项、§5.2、§5.3、§5.4、§5.5、§5.6、§10 均按此口径改写。
- Ready 规则已落地：唯一时点为 `H2` 四 checks 全绿后，唯一责任人为经理，且不产生 commit
  （§3.3 `:116-117`、§5.1 第 6 步 `:231`、§5.6 第 9 步 `:365-367`、§5.7 `:379-380`、§10 `:617`、§13 `:659`）。
- 失败原因：§4.1 第一阶段表格在 `release` gate 追加“另运行 `run-release-check`”（`:165`）。该命令
  （[`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `:425-474`）要求 manifest 已
  `RELEASE_APPROVED`、release 已批准、四个 checks 全绿且 PR 非 Draft；这些条件在请求 `release` 审批前都不成立。
  因此 `release` 审批申请被永久阻塞，AC-02 的 release 分支不可执行。详见 §6 与 N1。

### AC-03 PASS

- 12 行上限（`:186`）与六项固定内容（`:188-196`）同时存在。
- 三个 gate 均附精确 head 短 SHA，`release` 另附 `H1` 短 SHA（`:189`）。
- 第 3 项要求 `release` 申请包写明“审批覆盖 PR 完整 diff，同时包含 v1.1 与 v1.2，`main` 尚无 v1.1 基线”
  （`:190-191`）；第 4 项要求三个 gate 列出三个代码 checks 与 `delivery-gate` 预期状态，`release` 另注明
  `H2` 四 checks 条件（`:192-194`）。
- 5 分钟时效（`:198`）与全角色 80% 收口（`:198-200`、`:212-213`）同时存在。
- 申请包内容本身可如实填写；其发送前置受 N1 影响，归入 AC-02，不重复计入 AC-03。

### AC-04 PASS

- §5.0 集中定义 80% 收口（`:212-213`）、同 revision 续作（`:214-216`）、revision 提升条件（`:217`）、
  两次无效停止（`:218-219`）。
- §3.2 明确同 revision 续作与“续作原因”“上一会话完成到哪一步”（`:101-103`）；§6.3 的 `FAILED` 处理
  与“同一错误现象连续两次”禁令一致（`:471-477`）；§11 异常表补充“员工预算在写证据前耗尽”的处置（`:634`）。
- 三条规则互不矛盾：同 revision 续作只在范围、AC、允许路径、技术边界均未变化时适用；任一变化提升 revision；
  两次无效停止是失败处理边界，不构成无限续作许可。

### AC-05 PASS

- §6.5 四行表覆盖 `verification` 语法、`merge-delivery` 非零、远端删除超时、`cleanup-delivery` 后异常，
  每行均有“禁止 / 允许 / 记录”三列（`:498-505`）。
- 分派前用 bridge 同一解析器预检、禁止 `!`/复杂管道/重定向、否定断言改用 `python3 -c` 或 `test`
  （§3.2 `:104-105`、§6.1 `:428-429`）。
- `merge-delivery` 非零先核对 PR 状态、已 `MERGED` 只补记录并写 `merge_reconciliation`，
  PR 仍 `OPEN` 才排查（§5.7 `:408-410`、§6.5 `:503`、§11 `:638`）。
- 远端删除超时改用 `gh api` 并记录 `remote_method`（§5.7 `:411-412`、§6.5 `:504`）。
- `cleanup-delivery` 为最后一步、清理后不再运行 `delivery-status`、审计用清理前快照与
  `delivery.json`（§5.7 `:413-416`、§6.5 `:505`、§11 `:639`）。未发现“重试 merge”或“清理后继续查状态”的许可。

### AC-06 PASS

- 附录 C 保留九项数据：13 个 bridge job、约 118 分钟、约 73 文件/13,533 行、
  Dev 59.7/QA 31.5/TL 23.9/PM 2.9 分钟、1 次并发缺陷返工、2 次前端 CI 失败、6 个 QA job、
  1 次 `release` 审批失效、约 8 小时 54 分等待（`:796-804`）。
- 来源口径已改为 v1.1 附录记录（`aef9176`）+ [`test-report.md`](../SPEC-03-01/test-report.md) revision 13，
  并明确 `delivery.json` 在本 worktree 不可读、未现场复核（`:791-794`）。
- 否定部署表述检查输出为空（见 §10）；`release_mode` 固定 `dry-run`（§8 `:560`、§13 `:664-670`）。
- 真实 GitHub 能力仍标注为待经理执行（§7.2 `:535-538`、§14 `:697-698`）。

## 4. F1～F8 关闭核对

| 编号 | 结论 | 证据与说明 |
| --- | --- | --- |
| F1 | CLOSED | §5.5 第 5、7 步改为三个代码 checks `SUCCESS` + `delivery-gate` 预期未就绪失败才可 `PASS`/进入 `IN_QA`（`:325-330`） |
| F2 | NOT CLOSED | §4.1/§4.2/§5.6/§7.2 已删除“请求 release 审批前四 checks 全绿”，改为 `H1` 三代码 checks + 预期失败、`H2` 后四 checks（`:163-166`、`:192-194`、`:352-355`、`:533-534`）；但 §4.1 同时要求审批前运行 `run-release-check`，release 审批仍不可执行，同类循环依赖以该命令重现，见 N1 |
| F3 | CLOSED | §5.4 第 7～8 步等待三个代码 checks，`delivery-gate` 预期失败不阻断进入 `IN_REVIEW`（`:305-307`） |
| F4 | CLOSED | Ready 唯一时点 `H2` 四 checks 全绿后、唯一责任人经理、不产生 commit；§3.3、§5.1、§5.6、§5.7、§10、§13 一致（`:116-117`、`:231`、`:365-367`、`:379-380`、`:617`、`:659`） |
| F5 | CLOSED | §5.4 第 5 步改为推送到既有分支并“更新既有 Draft PR”，明确不得重复创建（`:293-297`） |
| F6 | CLOSED | §4.2 第 3 项与 §5.6 第 7 步写明审批覆盖 PR 完整 diff、同时包含 v1.1 与 v1.2、`main` 尚无 v1.1 基线（`:190-191`、`:356-357`） |
| F7 | CLOSED | 附录 C 来源改为 v1.1 附录记录 + revision 13，写明 `delivery.json` 不可读、未现场复核（`:791-794`） |
| F8 | CLOSED | §10 按 `IN_REVIEW`/`IN_QA` 与 release/合并阶段分列，并核对 Ready 责任人与时点（`:613-617`） |

补充：设计 §3 把 §7 标为“保留”，但 Dev 修改了 §7.2 的 release 审批句。该句原文与 F2 同源，
修改后与两阶段口径一致，且 Dev 已在实现报告 §7.4 如实记录偏差。属于消除矛盾的必要的连带修正，不视为越界。

## 5. 两阶段 checks 与 Ready 一致性

逐处核对结果：

| 位置 | 表述 | 结论 |
| --- | --- | --- |
| §4.1 第一阶段 `:163-165` | 三代码 checks `SUCCESS`；`delivery-gate` 预期未就绪失败；`release` 另运行 `run-release-check` | 前半一致；`run-release-check` 前置不可执行（N1） |
| §4.1 第二阶段 `:166` | `H2` 四 checks 全绿才可合并 | 一致 |
| §4.2 第 4 项 `:192-194` | 三代码 checks + 预期失败；release 注明 `H2` 四 checks 条件 | 一致 |
| §5.1 第 6 步 `:229-231` | 阶段 0 创建 Draft PR 骨架；此时不得标记 Ready | 一致 |
| §5.2/§5.3 `:252`、`:277` | 请求审批前按 §4.1 检查 | 一致（但继承 §4.1 的 N1） |
| §5.4 第 7～8 步 `:305-307` | 等待三代码 checks；预期失败不阻断 | 一致 |
| §5.5 第 5、7 步 `:325-330` | 三代码 checks + 预期失败才 `PASS`/进 QA | 一致 |
| §5.6 第 6 步 `:352-355` | `H1` 三代码 checks + 预期失败后请求发布审批 | 一致 |
| §5.6 第 8～9 步 `:358-367` | 记录 `H1`、`RELEASE_APPROVED`、`publish-stage` 形成 `H2`；`H2` 四 checks 全绿后经理标记 Ready | 一致 |
| §5.7 `:375-386` | 合并前要求 PR 已 Ready、`H2` 四 checks 全绿、`run-release-check` 通过 | Ready 与四 checks 一致；`run-release-check` 位于 Ready 之后，可执行 |
| §7.2 `:533-534` | release 审批基于 `H1` 三代码 checks；合并基于 `H2` 四 checks | 一致 |
| §7.3 `:548-549` | 快速路径：`H2` → 四个 checks → `run-release-check` → merge | 缺少“标记 Ready”，顺序不可执行（N2） |
| §10 `:613-617` | 分阶段核对 checks；Ready 唯一时点 | 一致 |
| §13 `:659` | 已审批且已标记 Ready 的 PR 才可合并 | 一致 |
| §14 `:685-688` | v1.2 勾选项按两阶段与 Ready 责任人重写 | 一致 |

全文扫描确认：所有“四个必需 checks 全绿”表述均出现在 `H2`/合并时点，未发现“任何阶段四 checks 全绿”的旧口径残留。
Ready 的时点与责任人唯一，且与 `merge-delivery` 拒绝 Draft PR 的行为一致（[`publish.py`](../../../tools/agent_bridge/publish.py) `:546-547`）。

## 6. release 门禁时序复核

### 6.1 `run-release-check` 的实际行为

[`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `run_release_check`（`:425-501`）依次执行：

1. `validate_delivery(worktree, task_id, head)`（`:435`），其中：
   - `manifest:status` 必须属于 `RELEASE_APPROVED`/`MERGED`（`:206-213`、`:37-38`）；
   - `quality_gate:{code_review,tests,delivery_gate}` 必须全部为 `passed`（`:214-220`）；
   - 必须有 `release` approved 事件且产物哈希匹配（`:246-270`）；
   - 必需材料（含 `test-report.md`、`release.md`）必须存在（`:233-244`）。
2. 读取 PR 并检查 `pr_head == head`、`pr_not_draft`（`:463-469`）——Draft PR 直接失败。
3. `verify_required_checks` 要求 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 全部 `SUCCESS`
   （`:470-474`；[`gh.py`](../../../tools/agent_bridge/gh.py) `:102-125`）。
4. 逐条执行契约 `verification`（`:476-492`）。

[`README.md`](../../../tools/agent_bridge/README.md) `:171-179` 对该命令的描述与上述实现一致，且该 CLI
没有“仅本地、跳过 PR/checks”的选项（`bridge.py:144-148`）。

### 6.2 时序结论

| 时点 | manifest 状态 | release 事件 | PR Draft | `delivery-gate` check | `run-release-check` 能否通过 |
| --- | --- | --- | --- | --- | --- |
| 请求 `release` 审批前（§4.1 第一阶段） | `IN_QA`/`IN_DEVELOPMENT` | 无 | 是（Draft） | 失败（预期未就绪） | **不能** |
| 用户批准后、推送 `H2` 前 | `RELEASE_APPROVED` | 已记录 | 是（Draft） | 失败（head 仍为 `H1`） | 不能（`pr_not_draft` 与四 checks 不满足） |
| `H2` 推送后、四 checks 未全绿 | `RELEASE_APPROVED` | 已记录 | 是（Draft） | 运行中/失败 | 不能 |
| `H2` 四 checks 全绿、标记 Ready 后 | `RELEASE_APPROVED` | 已记录 | 否（Ready） | `SUCCESS` | **能** |

因此，`run-release-check` 只能作为**合并前**检查（§5.7 `:385-386` 的用法正确），
不能作为**请求 `release` 审批前**的前置条件。§4.1 `:165` 把它放进第一阶段，形成
“审批前必须运行 → 运行要求审批已记录 → 审批又要求运行通过”的循环依赖，属于阻断性不可执行问题（N1）。

### 6.3 次要顺序问题

§7.3 `:548-549` 的快速路径写作“`publish-stage` 生成 `H2` → 等待四个 checks → `run-release-check` →
`merge-delivery`”，漏掉“标记 Ready”。由于 `run-release-check` 要求 `pr_not_draft`（`:465-469`），
按该顺序执行会在 `run-release-check` 阶段失败；正确顺序应为“四 checks → 标记 Ready → `run-release-check` →
`merge-delivery`”，与 §5.6 第 9 步、§5.7 前置条件一致（N2）。

## 7. 角色边界、审批与安全检查

- 三个用户审批点未改变：仍为 `requirements`、`design`、`release`，绑定产物与授权下一步与 v1.0 一致
  （§4 `:136-142`）。没有新增或删除审批点。
- 产物哈希与 `H1 -> H2` 绑定未放宽：§4 `:151-154`、§4.1 `:180-182`、§5.6 `:358-364`、§5.7 `:375-378`、
  §9 `:566-595` 仍要求审批绑定哈希、release 绑定 `H1`、`H2` 仅允许 `approvals.toml`/`manifest.toml` 元数据提交。
- 分支保护与必需 checks 未放宽：§7.1 `:511-519` 仍为 `main` 只能经 PR、四个必需 checks、`strict=true`、
  禁止直推/强推/删除；§7.2 仍要求经理在真实仓库执行 `protect-main`。
- 安全规则未放宽：§12 `:644-653` 仍禁止 `rm -rf`、force push、直推 `main`、提交 `.env`/令牌/`.agent-bridge/`，
  浏览器令牌仍限定 `sessionStorage`，Dex 静态用户仍限本地。
- 路径边界：PR diff 只出现 `docs/delivery/MGR-06/*`、`docs/development/MANAGER_PLAYBOOK.md` 和
  `docs/tasks/MGR-06-playbook-efficiency.md`；没有 `backend/`、`frontend/`、`.github/`、
  `tools/agent_bridge/` 或迁移改动。Dev 返工提交 `9c42ec8` 只改手册与实现报告。
- 审批记录：`approvals.toml` 中 requirements Revision 2 与 design Revision 2 的 approved 事件哈希，
  与本次独立计算的 SHA-256 一致；`release` gate 仍为未批准，符合当前阶段。
- 结论：未发现以“效率优化”为名放宽审批、门禁、分支保护或安全规则，也未发现虚构部署或真实 CI 结论。

## 8. 发现

### N1（阻断）`release` 审批前要求 `run-release-check`，形成新的循环依赖

- 位置：[`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) `:165`；
  [`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `:425-474`、`:206-220`、`:246-270`、`:463-474`；
  [`gh.py`](../../../tools/agent_bridge/gh.py) `:102-125`。
- 现象：§4.1 第一阶段（请求 `release` 审批前）要求“经理已独立验证（`release` gate 另运行
  `run-release-check`）”。但 `run_release_check` 要求 manifest 已 `RELEASE_APPROVED`、release 事件已批准、
  `quality_gates` 全 `passed`、PR 非 Draft、四个 checks 全 `SUCCESS`；这些条件只有在用户批准、`H2` 形成、
  四 checks 全绿并标记 Ready 后才成立。
- 影响：按字面执行，`release` 审批申请永远无法发出，流程再次在 release 门禁处死锁；这与 F2 要消除的
  不可执行问题同类，且会连带影响 AC-02、AC-03（申请无法发出）和 §5.6 第 6～7 步。
- 建议：从 §4.1 第一阶段删除 `run-release-check` 前置；保留 §5.7/§7.3 的合并前 `run-release-check`，
  并明确其执行顺序为“`H2` 四 checks 全绿 → 经理标记 Ready → `run-release-check` → `merge-delivery`”。
  若确实需要在审批前做本地验证，应使用不依赖 `RELEASE_APPROVED`、release 事件、Draft 状态和四 checks 的
  独立只读检查，并在手册中写明命令，不能声称 `run-release-check` 已在审批前通过。
  由于 `design.md` §4.2 也提到以本地 `run-release-check` 置 `quality_gates`，若修正涉及设计口径，
  应由经理评估是否提升设计 revision 并重新取得用户 `确认技术方案`。

### N2（高）§7.3 快速合并路径漏掉“标记 Ready”，顺序不可执行

- 位置：[`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) `:548-549`；
  [`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) `:463-469`。
- 现象：快速路径写作“`H2` → 等待四个 checks → `run-release-check` → `merge-delivery`”，未写“标记 Ready”。
- 影响：`run_release_check` 要求 `pr_not_draft`；若经理按该顺序在四 checks 全绿后、Ready 前运行，
  会因 Draft 状态失败，进而无法合并。§5.6 第 9 步与 §5.7 虽已写明 Ready，但 §7.3 作为合并规则摘要
  给出的顺序是错的，容易误导执行。
- 建议：把 §7.3 改为“`publish-stage` 生成 `H2` → 等待四个 checks → 经理标记 Ready →
  `run-release-check` → `merge-delivery`”，与 §5.6/§5.7 完全一致。

### N3（中/高）“预期未就绪失败”枚举只写 `pending`，未覆盖 `code_review=failed`

- 位置：[`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) `:168-171`（定义）、`:325-326`（TL `PASS` 条件）；
  CI run `49058836377` 日志；[`requirements.md`](requirements.md) `:158`。
- 现象：手册把预期失败限定为“`quality_gates` 尚为 `pending`、必需材料缺失或前序 gate 尚未批准”。
  本次 head 的实际失败包含 `quality_gate:code_review: code_review=failed`，既不是 `pending`，也不是
  “前序 gate 尚未批准”（requirements/design 已批准）。按严格字面，它不属于“预期未就绪失败”，
  而应视为真实失败；这会使 §5.5 在当前返工状态下无法给出 `PASS`。
- 影响：返工后 `code_review` 质量门禁常处于 `failed`（上一轮审查未通过）直到 TL 本轮 `PASS`；
  枚举过窄会把正常的返工状态误判为真实失败，阻断 TL 复审或迫使经理不当修改质量门禁。
- 建议：把枚举改为“`quality_gates` 尚未全部 `passed`（`pending` 或因上一轮审查失败）”，
  同时保留“哈希不匹配、脚本异常、契约解析失败、分支/PR 形状错误、基础设施失败等仍为真实失败”。
  该修改不放松 `delivery-gate` 的合并条件，只修正“预期未就绪”的判定口径，使其与 AC-02 的
  “manifest 尚未到 release-ready”一致。本项不是对本次 `delivery-gate` 失败本身的阻断判定；
  按任务口径，该预期失败不单独构成 `CHANGES_REQUESTED`，但定义口径应在本轮一并修正。

### N4（低）§3.3 “PR 状态维护归 Dev”与“经理标记 Ready”存在表述张力

- 位置：[`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) `:115-117`；对照 `:293-297`。
- 现象：§3.3 写“实现提交和 PR 状态维护仍归 Dev”，紧接着又规定 Ready 只能由经理在 `H2` 四 checks 全绿后执行；
  §5.4 第 5 步禁止 Dev 自行标记 Ready。两处合起来可理解，但“PR 状态维护”一词字面上包含 Ready。
- 影响：Dev 或经理可能对“谁可以改 PR 状态”产生歧义；不影响当前门禁实现。
- 建议：把 §3.3 改为“实现提交、PR 标题/正文维护归 Dev；Draft→Ready 状态转换只由经理在 §5.6 规定时点执行”，
  与 §5.4、§5.6 完全对齐。

### N5（低，可审计性）仓库内没有 Dev 返工阶段的任务契约

- 位置：[`docs/tasks/MGR-06-playbook-efficiency.md`](../../tasks/MGR-06-playbook-efficiency.md) `:6-36`；
  对照 [`implementation.md`](implementation.md) §7.1 与 [`design.md`](design.md) §7.2。
- 现象：仓库内唯一的 MGR-06 契约仍是 PM 阶段 `role=pm`、`revision=1`、`allowed_paths` 仅
  `requirements.md` 的版本；Dev 返工 job `TASK-20261213-100935-6120c3` 的契约/返工说明未入库。
- 影响：Dev 的允许路径只能依据设计 §5/§7.2 与实现报告核对（实际只改手册与 `implementation.md`，
  看起来在预期范围内），但无法从仓库内契约元数据直接验证。属于经理侧的可审计性缺口，不是 Dev 越界证据。
- 建议：经理在 `manifest.toml` 或交付记录中留存返工说明的 `allowed_paths`，或按制度为 Dev 阶段补一份契约文件；
  不要求 Dev 修改任何文件。

## 9. 残余风险与审查意见

- N1 修复需要同时核对 `design.md` §4.2 的措辞。该设计已由用户 `确认技术方案`；若修改设计文本，
  应按制度提升设计 revision 并重新取得用户确认，不能只在手册中静默改写。
- 两阶段口径仍依赖当前 [`delivery_gate.py`](../../../tools/agent_bridge/delivery_gate.py) 的实现。
  若未来把 `delivery-gate` 改为 gate-aware 模式，手册 §4.1、§5.6、§7.2/§7.3 必须同步更新。
- 附录 C 的逐 job 精确时长仍无法在本 worktree 用 `delivery.json` 复核；本次只确认来源口径已如实改写，
  未新增或美化数字。若后续发现数字差异，应由经理在可访问 bridge 数据的环境补证。
- SPEC-03 的 flaky 风险仍在（2 次前端 CI 失败、6 个 QA job）；本轮规则只能降低复发概率，不能消除。
- 真实 GitHub 分支保护、PR 与 CI 只能由经理在授权后验证；TL 未声称验证过真实生产部署。
- PR #7 同时包含 v1.1 与 v1.2；`release` 审批必须覆盖完整 diff，申请包已要求写明。
- 审查意见：最小返工范围是 N1、N2、N3 的手册措辞修正；N4 可同批修正，N5 由经理补审计记录。
  N1 若涉及设计口径，需先确认是否需要设计 revision。修复后由 Dev 重新提交，TL 复审时重点检查：
  §4.1 不再要求审批前通过 `run-release-check`、§7.3 顺序包含 Ready、预期失败枚举覆盖
  `quality_gates` 非 `passed` 状态；其余 AC 与 F1～F8 不需要重做。

## 10. 实际执行的验证

| # | 命令 | 退出码 | 输出摘要 |
| --- | --- | --- | --- |
| 1 | `git rev-parse HEAD` | 0 | `01bfee652e10749fa16f91fe7ffa7adb5f06cd65` |
| 2 | `git diff --stat main...01bfee6` | 0 | 8 文件，1688 insertions，49 deletions |
| 3 | `git diff --name-status main...01bfee6` | 0 | 仅交付文档、手册与任务契约 |
| 4 | `git show --stat 9c42ec8` | 0 | 仅 `MANAGER_PLAYBOOK.md` 与 `implementation.md` |
| 5 | `git show --stat 01bfee6` | 0 | 仅 `manifest.toml` |
| 6 | `gh pr view 7 --json ...` | 0 | head `01bfee6`、`OPEN`、`isDraft=true`、`MERGEABLE` |
| 7 | `gh pr checks 7` | 1（含失败 check） | backend pass、frontend pass、agent-bridge pass、delivery-gate fail |
| 8 | `gh run view 49058836377 --log-failed` | 0 | `status=IN_DEVELOPMENT`、`code_review=failed`、tests/delivery_gate pending、缺 test-report/release、缺 release 事件 |
| 9 | `python3` 计算 requirements/design SHA-256 | 0 | 与 `approvals.toml` 的 Revision 2 哈希一致 |
| 10 | `git merge-base --is-ancestor aef9176 main` | 1 | `aef9176` 不是 `main` 的祖先（v1.1 未合并证据） |
| 11 | 手册链接检查（Python） | 0 | `broken links: []` |
| 12 | 手册否定部署表述检查（Python） | 0 | `affirmative deployment claims: []` |
| 13 | `git diff --check` | 0 | 无输出 |
| 14 | 阅读 `delivery_gate.py`、`gh.py`、`bridge.py`、bridge README | 0 | 确认 `run-release-check` 的 `RELEASE_APPROVED`、release 事件、非 Draft 和四 checks 条件，以及无本地跳过选项 |

本报告自身的元数据验证（全部实际执行）：

| # | 命令 | 退出码 | 输出摘要 |
| --- | --- | --- | --- |
| 15 | `test -s docs/delivery/MGR-06/code-review.md` | 0 | 文件存在且非空 |
| 16 | `rg -n '^## ' docs/delivery/MGR-06/code-review.md` | 0 | 输出 §1～§10 共 10 个二级标题 |
| 17 | `rg -n '\*\*结论：(PASS|CHANGES_REQUESTED)\*\*' docs/delivery/MGR-06/code-review.md` | 0 | 命中 `**结论：CHANGES_REQUESTED**` |
| 18 | `rg -n '01bfee6|精确 head|三个代码 checks|delivery-gate|预期未就绪' docs/delivery/MGR-06/code-review.md` | 0 | 均有命中 |
| 19 | `rg -n 'F1|F2|F3|F4|F5|F6|F7|F8' docs/delivery/MGR-06/code-review.md` | 0 | F1～F8 均有命中 |
| 20 | `rg -n 'run-release-check|H1|H2|标记 Ready' docs/delivery/MGR-06/code-review.md` | 0 | 均有命中 |
| 21 | 本报告链接检查（Python） | 0 | `broken links: []` |
| 22 | `git diff --check` | 0 | 无输出 |
