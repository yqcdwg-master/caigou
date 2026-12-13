# MGR-06 测试报告（QA Revision 1）

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 1 |
| Spec | MGR |
| 阶段 | 测试与验收（qa） |
| 角色 | QA（受开发经理管理） |
| 日期 | 2026-12-13 |
| QA 输入代码 head | `3102926`（含 TL `PASS` 与经理阶段元数据） |
| 实际读取 CI 的 PR head | `73ac3f4`（`task/MGR-06` → `main`，Draft PR #7） |
| 依据需求 | [`requirements.md`](requirements.md)（Revision 2） |
| 依据设计 | [`design.md`](design.md)（Revision 3） |
| 依据实现 | [`implementation.md`](implementation.md)（Revision 5） |
| 依据审查 | [`code-review.md`](code-review.md)（Revision 4，技术结论同 Revision 3：`PASS`） |
| 依据审批 | [`approvals.toml`](approvals.toml) |
| 依据手册 | [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md)（v1.2） |

**结论：BLOCKED**

说明：MGR-06 是文档型交付，QA 对交付文档本身的核对、审批哈希核对、N1～N4 规则可执行性核对均通过；
但当前 PR head `73ac3f4` 上必需的 `frontend` 代码 check 为 `FAILURE`，不满足“请求审批前三个代码 checks
全部 `SUCCESS`”的前置条件。按 `MANAGER_PLAYBOOK.md` §4.1，此时不得请求 `release` 审批。QA 不决定是否上线，
只如实记录 CI 事实并给出发布建议。

## 1. 测试范围

- **范围内**：精确 head 与 diff 范围核对；`requirements`/`design` 审批哈希与已批准事件核对；TL `PASS` 确认；
  当前 PR head 四个必需 checks 的实际状态读取；`delivery-gate` 失败项是否全部属于“预期未就绪”；
  手册 N1～N4 规则的可执行性关键词与语义核对；文档链接、空白与 diff 检查。
- **范围外**：不运行后端/前端产品测试；不执行 `run-release-check`；不执行 PR 操作、合并、部署或任何 GitHub 写操作；
  不修改产品代码、手册、需求、设计、实现、审查、审批、任务契约、workflow 或 bridge。
- **未运行产品测试的原因**：本任务 `allowed_paths` 仅含本报告与 [`release.md`](release.md)，产品代码与测试代码均未变更；
  契约明确“本任务只改文档，不要求运行前后端产品测试”。因此本节不声称已运行任何前后端产品测试。

## 2. 精确 head 与 diff 范围（实际读取）

- QA 输入代码 head：`3102926`（`chore(manager): record MGR-06 tl review stage`，仅改 [`manifest.toml`](manifest.toml)）。
- 当前 PR head：#7 `headRefOid = 73ac3f4d8f77d7f8c69b0872201ff19f05f844b9`，`state=OPEN`，`isDraft=true`，
  `mergeable=MERGEABLE`，base `main`。
- `3102926..73ac3f4` 只改三份经理编排/措辞文件，未改变交付实现输入：
  - [`code-review.md`](code-review.md)：Revision 4 仅措辞修订（历史结论字面改为“未通过”），技术结论、精确 head、
    N1～N4 关闭证据与全部低严重度发现不变。
  - [`manifest.toml`](manifest.toml)：经理阶段元数据（`updated_at`、bridge job ID）。
  - `docs/tasks/MGR-06-playbook-efficiency.md`：经理任务契约调整。

`git diff --stat main...3102926`（QA 输入 head）：

```text
 docs/delivery/MGR-06/approvals.toml      |  98 ++++++
 docs/delivery/MGR-06/code-review.md      | 291 ++++++++++++++++
 docs/delivery/MGR-06/design.md           | 561 +++++++++++++++++++++++++++++++
 docs/delivery/MGR-06/implementation.md   | 249 ++++++++++++++
 docs/delivery/MGR-06/manifest.toml       |  30 ++
 docs/delivery/MGR-06/requirements.md     | 260 ++++++++++++++
 docs/development/MANAGER_PLAYBOOK.md     | 444 +++++++++++++++++++++++---
 docs/tasks/MGR-06-playbook-efficiency.md | 153 +++++++++
 8 files changed, 2030 insertions(+), 56 deletions(-)
```

`git diff --stat main...73ac3f4`（当前 PR head）：8 个文件，1987 insertions / 56 deletions；文件集合与上表相同，
差异来自经理契约与审查措辞修订。diff 未触及 `backend/`、`frontend/`、`.github/`、`tools/agent_bridge/`、
`docs/specs/`，符合文档型交付边界。

## 3. 审批哈希与 TL 结论核对

| 项 | 期望（`approvals.toml` / 报告） | 实测（`shasum -a 256`） | 结果 |
| --- | --- | --- | --- |
| `requirements` 已批准事件 | `2ed550824ecf2a4b06e724c77ac7089764384c65415af46ee577729f4e62f7ba` | 同值 | 一致 |
| `design` 已批准事件 | `d38444292aa3f7c632e388ead8d3adb8da59697d28d89cbfae7ce3166b5c9363` | 同值 | 一致 |
| TL 审查结论 | `PASS` | [`code-review.md`](code-review.md) 第 29 行 `**结论：PASS**` | 一致 |

- `approvals.toml` 中较早的 `requirements`/`design` 批准事件已被 `invalidated`，属 Revision 1/2 历史，未计入当前有效审批；
  当前有效事件为 `requirements` Revision 2、`design` Revision 3，上述哈希与其一致。
- `release` gate 尚无批准事件；`delivery-gate` 报 `gate:release`/`release:commit` 缺失属预期未就绪，见 §4。
- TL `PASS` 的对象是 Dev Revision 5 的实现提交 `5d1519112921d69b9e91cbc8cf55c2e73377e982`；
  `code-review.md` Revision 4 声明仅修订措辞，未重新审查实现。本次核对该声明与文件内容一致。

## 4. 当前 PR head 的 CI 状态（实际读取，未虚构）

读取命令：`gh pr view 7 --json ...`、`gh pr checks 7`、`gh run view <run> --log-failed`。
读取时 head = `73ac3f4d8f77d7f8c69b0872201ff19f05f844b9`。

| Check | 状态 | 用时 | run | 判定 |
| --- | --- | --- | --- | --- |
| `backend` | `pass` | 1m43s | `49067296082` | 通过 |
| `frontend` | **`fail`** | 1m22s | `49067296124` | **真实失败，阻断审批前置** |
| `agent-bridge` | `pass` | 18s | `49067296162` | 通过 |
| `delivery-gate` | `fail` | 4s | `49067296105` | 预期未就绪失败（见下） |

### 4.1 `frontend` 失败事实

- 用例结果：`Test Files 26 passed (26)`、`Tests 156 passed (156)`、`Errors 1 error`，进程退出码 1。
- 失败性质：Vitest 捕获 1 个 unhandled error——`ReferenceError: window is not defined`，来源
  `src/app/pages/FxRatesPage.test.tsx`，发生在测试环境已拆除之后（`caught after test environment was torn down`）。
- 判定：这是当前 head 上一个未通过的**必需代码 check**；按 `MANAGER_PLAYBOOK.md` §4.1，
  请求 `release` 审批前的精确 head 上 `backend`、`frontend`、`agent-bridge` 必须全部 `SUCCESS`，
  任一失败即禁止请求审批。该失败与 MGR-06 的文档 diff 无因果关系（本任务未改前端），但与 SPEC-03 记录的前端
  flaky 现象同类，仍必须视为阻断，待重跑转为 `SUCCESS` 后才满足前置条件。QA 不执行重跑或任何 GitHub 写操作。

### 4.2 `delivery-gate` 失败项核对（全部属于预期未就绪集合）

`gh run view 49067296105 --log-failed` 输出 8 项失败：

```text
manifest:status: status=IN_REVIEW
quality_gate:code_review: code_review=failed
quality_gate:tests: tests=pending
quality_gate:delivery_gate: delivery_gate=pending
material:test-report.md: 缺失
material:release.md: 缺失
gate:release: 缺少 release 事件
release:commit: 缺少 approved release 事件
```

逐项映射 `MANAGER_PLAYBOOK.md` §4.1 预期集合：① `manifest` 未到 `RELEASE_APPROVED`/`MERGED`；
② `quality_gates` 尚未全部 `passed`（含 `code_review=failed`、`tests=pending`、`delivery_gate=pending`）；
③ 必需材料 `test-report.md`/`release.md` 尚未提交落盘；④ `release` 事件尚未记录。**未出现**哈希不匹配、
契约解析失败、分支/PR 形状错误、`release_mode` 非 `dry-run`、脚本异常或基础设施失败等真实失败。
因此 `delivery-gate` 在此 head 的失败属预期，不阻断审批前置中的“预期未就绪失败”语义。

> 注：该 CI 读取时本报告与 [`release.md`](release.md) 尚未提交（工作区新建）。CI 只读取已提交 head 内容，
> 故仍报两份材料缺失；本报告不据此声称它们已通过门禁。

## 5. N1～N4 文档规则可执行性核对

| 编号 | 核对项 | 手册证据（当前工作区行号） | 结果 |
| --- | --- | --- | --- |
| N1 | 审批前**禁止运行** `run-release-check`，它只用于合并前；唯一顺序 `H2 → 四 checks → Ready → run-release-check → merge` | §4.1 第 191-194 行；§5.6 第 392 行；§7.2 第 574 行 | 通过 |
| N1 同源 | `quality_gates.delivery_gate = passed` 是经理依据静态证据链写入的**输入声明**，不是 `run-release-check` 输出 | §4.1 第 206-211 行、第 403 行 | 通过 |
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
| 2 | `git diff --stat main...3102926` | 8 文件，2030 insertions / 56 deletions，见 §2 |
| 3 | `git diff --name-status main...3102926` | 仅交付文档、手册与任务契约，无 `backend/`/`frontend/`/`.github/`/`tools/agent_bridge/` |
| 4 | `shasum -a 256 requirements.md design.md` | 与 `approvals.toml` 已批准事件一致 |
| 5 | 手册链接存在性 Python 检查 | 输出 `playbook broken links: []`，退出码 0 |
| 6 | 手册肯定性部署表述 Python 检查 | 输出 `affirmative deployment claims: []`，退出码 0 |
| 7 | 本报告与 `release.md` 链接存在性 Python 检查 | 输出 `broken links: []`，退出码 0 |

## 7. 缺陷与残余风险

### 7.1 缺陷

| 编号 | 严重度 | 现象 | 影响 | 建议处置 |
| --- | --- | --- | --- | --- |
| D1 | 阻断（当前 head） | PR head `73ac3f4` 的 `frontend` check 失败：156/156 用例通过，但 `FxRatesPage.test.tsx` teardown 抛出 unhandled `ReferenceError: window is not defined` | 三代码 checks 未全绿，按 §4.1 不得请求 `release` 审批 | 由经理在授权范围内重跑该 check 或等待新 head；转为 `SUCCESS` 前不得进入审批 |

### 7.2 残余风险

- **CI flaky 风险**：D1 与 SPEC-03 记录的 2 次前端 CI 失败同属测试环境时序类问题；重跑可能通过，但根因未在
  MGR-06 范围内修复（MGR-06 只改文档），规则只能降低复发概率，不能消除。
- **`delivery-gate` 实现依赖**：两阶段口径以当前 `tools/agent_bridge/delivery_gate.py` 为准；本次未修改 bridge。
- **PR 同时包含 v1.1 与 v1.2**：`main` 上的手册仍为 v1.0，PR #7 的实际 diff 同时交付 v1.1 与 v1.2；
  `release` 审批必须覆盖完整 diff，申请包须如实写明。
- **审批尚未发生**：`release` gate 尚无批准事件；本报告不构成任何审批或上线判断。
- **未验证真实部署**：本次未执行 `run-release-check`、未合并、未部署、未通知客户；`release_mode` 保持 `dry-run`。

## 8. 发布建议与 QA 边界

- 在 D1 关闭（`frontend` 转为 `SUCCESS`）前，**不建议**请求 `release` 审批；这符合 §4.1 的硬前置，不是 QA 的
  上线决定。
- TL `PASS`、审批哈希、N1～N4 规则、文档链接与 diff 边界均已核对通过；D1 关闭后可进入经理的审批前置复核。
- QA 不决定是否上线；不执行 PR、合并、部署或真实 GitHub 写操作；`run-release-check` 未运行，也不声称已通过。

## 9. 未验证项

- 未运行后端/前端产品测试（本任务只改文档，且产品代码未变更）。
- 未直接读取 `3102926` 的历史 check-runs（契约工具白名单不含 `gh api`/`gh run list`；实际读取的是当前 PR head
  `73ac3f4` 的 checks，其与 `3102926` 仅差经理元数据/措辞与契约调整）。
- 未验证真实分支保护、真实生产部署或迁移；这些仍由经理在授权后执行。
