# MGR-06 测试报告（QA Revision 3）

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 3 |
| Spec | MGR |
| 阶段 | 测试与验收（qa） |
| 角色 | QA（受开发经理管理） |
| 日期 | 2026-12-13 |
| QA 输入代码 head | `49eea45`（`chore(manager): record MGR-06 qa stage`） |
| 实际读取 CI 的 PR head | `49eea451b0e120027237683d936a1bc9019913af`（`task/MGR-06` → `main`，Draft PR #7） |
| 依据需求 | [`requirements.md`](requirements.md)（Revision 2） |
| 依据设计 | [`design.md`](design.md)（Revision 3） |
| 依据实现 | [`implementation.md`](implementation.md)（Revision 5） |
| 依据审查 | [`code-review.md`](code-review.md)（Revision 4，技术结论同 Revision 3：`PASS`） |
| 依据审批 | [`approvals.toml`](approvals.toml) |
| 依据手册 | [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md)（v1.2） |
| 上一轮报告 | 本文件 Revision 1（结论 `BLOCKED`，记录 D1） |

**结论：PASS**

说明：在精确 head `49eea45` 上，`backend`、`frontend`、`agent-bridge` 三个代码 check 均为 `SUCCESS`；
`delivery-gate` 仍为 `FAILURE`，但其 6 个失败项全部属于 `MANAGER_PLAYBOOK.md` §4.1 的“预期未就绪失败”集合，
未发现哈希不匹配、契约解析失败、分支/PR 形状错误或基础设施失败。Revision 1 记录的 D1（`frontend` 失败）
已因重跑后 `SUCCESS` 而关闭。QA 不决定是否上线；`release` gate 尚无批准事件，本报告不构成任何审批，
也不声称 `run-release-check` 已运行或通过。

## 0. 修订记录

| Revision | 日期 | 变更摘要 |
| --- | --- | --- |
| 1 | 2026-12-13 | 初始测试报告；因 PR head `73ac3f4` 的 `frontend` check 失败给出 `BLOCKED`，记录 D1。 |
| 2 | 2026-12-13 | 实际读取精确 head `49eea45` 的 checks：三项代码 checks 为 `SUCCESS`；`frontend` 经 3 次 attempt 后通过（前 2 次因同一 teardown flaky 失败）；`delivery-gate` 仍仅为预期未就绪失败。结论改为 `PASS`，关闭 D1；保留残余风险、`release` 边界与未验证项。 |
| 3 | 2026-12-13 | 仅修订 §7.2 中已过期的一条 `release.md` Revision 1 口径描述：`release.md` 已由 QA Revision 3 刷新为 Revision 2，与测试报告 `PASS` 一致。保留前端 flaky、PR 完整 diff、未审批与 dry-run 边界；结论仍为 `PASS`。 |

## 1. 测试范围

- **范围内**：精确 head 与 diff 范围核对；`requirements`/`design` 审批哈希与已批准事件核对；TL `PASS` 确认；
  当前 PR head 四个必需 checks 的实际状态读取；`frontend` 首次失败与重跑后的 run/job 证据核对；
  `delivery-gate` 失败项是否全部属于“预期未就绪”；手册 N1～N4 规则的可执行性关键词与语义核对；
  文档链接、空白与 diff 检查。
- **范围外**：不运行后端/前端产品测试；不执行 `run-release-check`；不执行 PR 操作、合并、部署或任何 GitHub 写操作；
  不修改产品代码、手册、需求、设计、实现、审查、审批、任务契约、workflow 或 bridge。
- **未运行产品测试的原因**：本任务 `allowed_paths` 仅含本报告，产品代码与测试代码均未变更；
  契约明确“本任务只改文档，不要求运行前后端产品测试”。因此本节不声称已运行任何前后端产品测试。

## 2. 精确 head 与 diff 范围（实际读取）

- Revision 1 的 QA 输入 head：`3102926`（`chore(manager): record MGR-06 tl review stage`，仅改 [`manifest.toml`](manifest.toml)）。
- Revision 2 的 QA 输入 head：`49eea45`（`chore(manager): record MGR-06 qa stage`）。
- 当前 PR head（`gh pr view 7` 实际读取）：`headRefOid = 49eea451b0e120027237683d936a1bc9019913af`，
  `state=OPEN`，`isDraft=true`，`mergeable=MERGEABLE`，base `main`，head `task/MGR-06`。
- `3102926..49eea45` 共 6 个提交，只改经理编排/措辞与 QA 材料，未改变交付实现输入：

```text
 docs/delivery/MGR-06/code-review.md      |  42 +++----
 docs/delivery/MGR-06/manifest.toml       |   6 +-
 docs/delivery/MGR-06/release.md          | 118 ++++++++++++++++++++
 docs/delivery/MGR-06/test-report.md      | 185 +++++++++++++++++++++++++++++++
 docs/tasks/MGR-06-playbook-efficiency.md | 103 +++++------------
 5 files changed, 357 insertions(+), 97 deletions(-)
```

- 变动内容：`code-review.md` 为 Revision 4 措辞修订（历史结论字面改为“未通过”，技术结论不变）；
  `manifest.toml` 为阶段元数据；`release.md`、`test-report.md` 为 Revision 1 材料落盘；
  任务契约为经理调整。diff 未触及 `backend/`、`frontend/`、`.github/`、`tools/agent_bridge/`、`docs/specs/`，
  符合文档型交付边界。

`git diff --stat main...49eea45`（当前 PR head）：

```text
 docs/delivery/MGR-06/approvals.toml      |  98 ++++++
 docs/delivery/MGR-06/code-review.md      | 295 ++++++++++++++++++++
 docs/delivery/MGR-06/design.md           | 561 ++++++++++++++++++++++++++++++++++
 docs/delivery/MGR-06/implementation.md   | 249 +++++++++++++
 docs/delivery/MGR-06/manifest.toml       |  30 ++
 docs/delivery/MGR-06/release.md          | 118 +++++++++++
 docs/delivery/MGR-06/requirements.md     | 260 +++++++++++++++++++
 docs/delivery/MGR-06/test-report.md      | 185 ++++++++++++++++++++
 docs/development/MANAGER_PLAYBOOK.md     | 444 ++++++++++++++++++++++++---
 docs/tasks/MGR-06-playbook-efficiency.md | 106 ++++++
 10 files changed, 2290 insertions(+), 56 deletions(-)
```

`git diff --name-status main...49eea45` 只含 `docs/delivery/MGR-06/`、`docs/development/MANAGER_PLAYBOOK.md`
与 `docs/tasks/MGR-06-playbook-efficiency.md`；无产品代码、workflow、bridge 或 spec 改动。

## 3. 审批哈希与 TL 结论核对

| 项 | 期望（`approvals.toml` / 报告） | 实测（Python `hashlib.sha256`） | 结果 |
| --- | --- | --- | --- |
| `requirements` 已批准事件 | `2ed550824ecf2a4b06e724c77ac7089764384c65415af46ee577729f4e62f7ba` | 同值 | 一致 |
| `design` 已批准事件 | `d38444292aa3f7c632e388ead8d3adb8da59697d28d89cbfae7ce3166b5c9363` | 同值 | 一致 |
| TL 审查结论 | `PASS` | [`code-review.md`](code-review.md) 第 29 行 `**结论：PASS**` | 一致 |

- `approvals.toml` 中较早的 `requirements`/`design` 批准事件已被 `invalidated`，属历史记录，未计入当前有效审批；
  当前有效事件为 `requirements` Revision 2、`design` Revision 3，上述哈希与其一致。
- `release` gate 尚无批准事件；`delivery-gate` 报 `gate:release`/`release:commit` 缺失属预期未就绪，见 §4.2。
- TL `PASS` 的对象是 Dev Revision 5 的实现提交 `5d1519112921d69b9e91cbc8cf55c2e73377e982`；
  `code-review.md` Revision 4 声明仅修订措辞，未重新审查实现。本次核对该声明与文件内容一致。

## 4. 当前 PR head 的 CI 状态（实际读取，未虚构）

读取命令：`gh pr view 7 --json ...`、`gh pr checks 7`、`gh run view <run> [--attempt n] --json ...`、
`gh run view <run> --log-failed`。读取时 head = `49eea451b0e120027237683d936a1bc9019913af`。

| Check | 状态 | 用时 | run / job | 判定 |
| --- | --- | --- | --- | --- |
| `backend` | `pass` | 1m43s | `49067718418` / `150933883146` | 通过 |
| `frontend` | `pass` | 58s | `49067718405` / `150934934131`（attempt 3） | 通过；D1 关闭 |
| `agent-bridge` | `pass` | 23s | `49067718434` / `150933887785` | 通过 |
| `delivery-gate` | `fail` | 11s | `49067718463` / `150933883497` | 预期未就绪失败（见 §4.2） |

### 4.1 `frontend` 首次失败与重跑后通过证据（D1 关闭）

| 时点 | run / attempt / job | 结果 | 关键日志 |
| --- | --- | --- | --- |
| 旧 head `73ac3f4`（Revision 1 读取） | `49067296124` / attempt 1 / `150932521453` | `FAILURE`（Test 步骤） | `Test Files 26 passed (26)`、`Tests 156 passed (156)`、`Errors 1 error`、`ReferenceError: window is not defined`（teardown 后触发） |
| 新 head `49eea45` 首次运行 | `49067718405` / attempt 1 / `150933890230` | `FAILURE`（Test 步骤） | 同一 unhandled error：`ReferenceError: window is not defined`，`caught after test environment was torn down` |
| 新 head `49eea45` 第二次运行 | `49067718405` / attempt 2 / `150934567729` | `FAILURE`（Test 步骤） | 同上；`Test Files 26 passed (26)`、`Errors 1 error` |
| 新 head `49eea45` 第三次运行 | `49067718405` / attempt 3 / `150934934131` | `SUCCESS` | `Test` 与 `Build` 步骤均 `success`，job 于 `04:44:49Z` 完成 |

- `gh pr checks 7` 当前把 `frontend` 报为 `pass`（58s），对应 run `49067718405` 的最新 attempt 3。
- 判定：精确 head `49eea45` 上 `frontend` 已转为 `SUCCESS`，Revision 1 的 D1 关闭。
- 同时必须记录：同一 head 的 attempt 1 与 attempt 2 仍以相同 teardown flaky 失败，说明根因未修复；
  D1 的关闭依据是“最新 attempt `SUCCESS`”，不是“失败已消失”。后续新 head 必须重新读取 checks，
  不得沿用本 head 的历史 `SUCCESS`。

### 4.2 `delivery-gate` 失败项核对（全部属于预期未就绪集合）

`gh run view 49067718463 --log-failed` 实际读取：必需材料 `test-report.md`、`release.md` 已被 head `49eea45`
包含且校验为 `ok: true`；`errors` 共 6 项：

```text
manifest:status: status=IN_QA
quality_gate:code_review: code_review=failed
quality_gate:tests: tests=pending
quality_gate:delivery_gate: delivery_gate=pending
gate:release: 缺少 release 事件
release:commit: 缺少 approved release 事件
```

逐项映射 `MANAGER_PLAYBOOK.md` §4.1 预期集合：

- ① `manifest:status` 尚未到 `RELEASE_APPROVED`/`MERGED`，当前为 `IN_QA`。
- ② `quality_gates` 尚未全部 `passed`：`code_review=failed` 属 §4.1 第 2 项明确允许的“上一轮结论为 `failed`，
  但当前精确 head 上已有 TL `PASS`”的情形；`tests=pending` 与 `delivery_gate=pending` 属尚未就绪。
- ③ 必需材料：本 head 上 `test-report.md`、`release.md` 已落盘且 `ok: true`，Revision 1 当时的“材料缺失”不再出现。
- ④ `release` 事件与 `release:commit` 尚未记录。

**未出现**契约缺失/解析失败、`task_id` 不匹配、分支/PR 形状错误、哈希不匹配、`release_mode` 非 `dry-run`、
脚本异常或基础设施失败等真实失败。因此该 `delivery-gate` 失败在此 head 属预期，不阻断第一阶段的
“预期未就绪失败”语义，但也不等于门禁已通过。

> 注：本报告 Revision 2 提交后将产生新的 PR head，CI 会重新运行。本报告只陈述 head `49eea45` 的事实，
> 不预判新 head 的 checks 结果；经理需在新 head 上重新读取四个必需 checks。

## 5. N1～N4 文档规则可执行性核对

| 编号 | 核对项 | 手册证据（当前工作区行号） | 结果 |
| --- | --- | --- | --- |
| N1 | 审批前**禁止运行** `run-release-check`，它只用于合并前；唯一顺序 `H2 → 四 checks → Ready → run-release-check → merge` | §4.1 第 191-194 行；§5.6 第 392 行；§7.2 第 574 行 | 通过 |
| N1 同源 | `quality_gates.delivery_gate = passed` 是经理依据静态证据链写入的**输入声明**，不是 `run-release-check` 输出 | §4.1 第 205-211 行、第 403 行 | 通过 |
| N2 | 快速路径包含“四个必需 checks 全绿 → 经理标记 Ready → `run-release-check` → `merge-delivery`” | §7.3 第 592 行；§5.7 第 416 行 | 通过 |
| N3 | “预期未就绪失败”覆盖 `quality_gates` **尚未全部 `passed`**，且不吞真实失败 | §4.1 第 168-184 行；§10 第 659 行 | 通过 |
| N4 | Dev 维护实现提交与“PR 标题/正文”；Draft→Ready 只由经理在 `H2` 四 checks 全绿后执行 | §3.3 第 115-117 行；§5.4 第 334 行 | 通过 |

补充语义核对：

- 手册中 `run-release-check` 的出现点均为“合并前 / Ready 后 / 验收记录 / 关闭勾选”语义，未发现“审批前必须运行或通过”的表述。
- 预期失败枚举明确列出真实失败清单（哈希不匹配、契约解析失败、分支/PR 形状、基础设施失败等），未把任意
  `delivery-gate` 错误归为预期。
- 依赖方向单一，无 A 要求 B、B 又要求 A 的回边。

## 6. 文档与仓库检查（实际执行）

| # | 命令 | 结果 |
| --- | --- | --- |
| 1 | `git diff --check` | 无输出（通过） |
| 2 | `git diff --stat main...49eea45` | 10 文件，2290 insertions / 56 deletions，见 §2 |
| 3 | `git diff --name-status main...49eea45` | 仅交付文档、手册与任务契约，无 `backend/`/`frontend/`/`.github/`/`tools/agent_bridge/`/`docs/specs/` |
| 4 | `python3` 计算 `requirements.md`、`design.md` SHA-256 | 与 `approvals.toml` 已批准事件一致，见 §3 |
| 5 | 手册链接存在性 Python 检查 | 输出 `playbook broken links: []`，退出码 0 |
| 6 | 手册肯定性部署表述 Python 检查 | 输出 `affirmative deployment claims: []`，退出码 0 |
| 7 | 本报告链接存在性 Python 检查 | 见 §10 验证结果 |

## 7. 缺陷与残余风险

### 7.1 缺陷

| 编号 | 严重度 | 现象 | 影响 | 状态 |
| --- | --- | --- | --- | --- |
| D1 | 阻断（原 head `73ac3f4`） | `frontend` check 失败：156/156 用例通过，但 teardown 抛出 unhandled `ReferenceError: window is not defined` | 三代码 checks 未能全绿 | **已关闭**：精确 head `49eea45` 上 run `49067718405` attempt 3 的 `frontend` 为 `SUCCESS`（详见 §4.1） |

### 7.2 残余风险

- **前端 CI flaky 根因未修复**：head `49eea45` 上 attempt 1、attempt 2 仍以同一 teardown 错误失败，attempt 3 才通过；
  与 SPEC-03 记录的 2 次前端 CI 失败同类。MGR-06 未修改前端，根因不在本任务范围；规则只能降低复发概率，
  后续任何新 head 都可能再次命中，必须重新读取 checks，不得把“曾通过”当作当前 head 的绿。
- **`delivery-gate` 的 `quality_gates` 声明**：`code_review=failed` 目前符合 §4.1 第 2 项的预期口径（同 head 有 TL `PASS`）；
  经理在请求 `release` 审批前需按静态证据链更新为 `passed`，该声明不是 `run-release-check` 输出。
- **`release.md` 已对齐**：[`release.md`](release.md) 已由 QA Revision 3 刷新为 Revision 2，其发布门禁、head 证据与
  D1 关闭记录均与本测试报告 `PASS` 结论一致。本报告只确认该过期口径已消除，不修改 `release.md` 内容。
- **PR 同时包含 v1.1 与 v1.2**：`main` 上的手册仍为 v1.0，PR #7 的实际 diff 同时交付 v1.1 与 v1.2；
  `release` 审批必须覆盖完整 diff，申请包须如实写明。
- **审批尚未发生**：`release` gate 尚无批准事件；本报告不构成任何审批或上线判断。
- **未验证真实部署**：本次未执行 `run-release-check`、未合并、未部署、未通知客户；`release_mode` 保持 `dry-run`。

## 8. 发布建议与 QA 边界

- 在 head `49eea45` 上，D1 已关闭，三个代码 checks 的最新 attempt 均为 `SUCCESS`，`delivery-gate` 失败项均属
  预期未就绪集合。以上为 QA 实测事实；§4.1 第一阶段门槛还包含“无 pending、无其他失败、无失败待重跑、
  无已知 flaky”，同一 head 上前两次 `frontend` attempt 曾因同一 flaky 失败，是否整体满足由经理结合 flaky 记录判定，
  QA 不代为判定。
- 本报告不是上线决定：`release` 审批仍需用户明确确认，并由经理按制度记录；QA 不参与该决定。
- 本报告提交后 head 会变化，经理必须在新 head 上重新读取四个必需 checks，并复核 `delivery-gate` 仍仅属预期未就绪。
- QA 不执行 PR、合并、部署或 GitHub 写操作；`run-release-check` 未运行，也不声称已通过。

## 9. 未验证项

- 未运行后端/前端产品测试（本任务只改文档，且产品代码未变更）。
- 未直接读取历史 head `3102926`、`783dbbc` 的 check-runs；本报告读取的是当前 PR head `49eea45` 的 checks。
- 未读取 attempt 3 的完整测试日志（job 结论与步骤状态为 `success`）；attempt 1/2 的失败摘要来自 `--log-failed`。
- 未验证真实分支保护、真实生产部署或迁移；这些仍由经理在授权后执行。
- 未运行 `run-release-check`，不声称其通过。

## 10. 验证命令与结果（Revision 3）

Revision 3 仅修订 §7.2 一条过期描述，未重新读取 CI 或变更任何测试事实。结果由 QA 在提交前逐条执行并记录。

| # | 命令 | 结果 |
| --- | --- | --- |
| 1 | `test -s docs/delivery/MGR-06/test-report.md` | 通过（文件非空） |
| 2 | `rg -n '结论：PASS' docs/delivery/MGR-06/test-report.md` | 命中，结论仍为 `PASS` |
| 3 | `rg -n 'release.md' docs/delivery/MGR-06/test-report.md` | 命中，§7.2 已改为“已对齐 / Revision 2” |
| 4 | `python3` 检查过期口径字符串 | 输出 `stale release revision note: False`，退出码 0 |
| 5 | `git diff --check` | 无输出（通过） |
| 6 | `git diff --stat` | 见交付回执，仅改本报告 |

Revision 2 中的 CI 读取命令（`gh pr checks 7`、`gh run view <run> --json ...`、`--log-failed`）为当时实测，
Revision 3 未重跑，也未预判提交后新 head 的 checks 结果。
