# MGR-06 发布清单（QA Revision 2）

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 2 |
| Spec | MGR |
| 阶段 | 发布准备（qa） |
| 角色 | QA（受开发经理管理） |
| 日期 | 2026-12-13 |
| QA 输入代码 head | `49eea45`（`chore(manager): record MGR-06 qa stage`） |
| 实际读取 CI 的 PR head | `49eea451b0e120027237683d936a1bc9019913af`（`task/MGR-06` → `main`，Draft PR #7） |
| 目标分支 | `task/MGR-06` → `main`（Draft PR #7） |
| `release_mode` | **`dry-run`** |
| 依据 | [`requirements.md`](requirements.md)（Revision 2）、[`design.md`](design.md)（Revision 3）、[`implementation.md`](implementation.md)（Revision 5）、[`code-review.md`](code-review.md)（Revision 4，`PASS`）、[`test-report.md`](test-report.md)（Revision 2，`PASS`）、[`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md)（v1.2） |
| 上一轮清单 | 本文件 Revision 1（基于 head `73ac3f4`，记录 `frontend` 阻断与 D1 未关闭） |

> 本清单只描述发布范围、dry-run 步骤、检查项与回滚方案，供经理在获得用户 `批准上线` 后执行。
> **真实生产部署不在本任务授权范围内**：本轮“批准上线”仅授权合并 `main` 与执行发布 dry-run，
> 不触发真实生产部署、生产迁移、DNS/证书变更或客户通知。QA 不决定是否上线。

## 0. 修订记录

| Revision | 日期 | 变更摘要 |
| --- | --- | --- |
| 1 | 2026-12-13 | 基于 head `73ac3f4` 的清单；记录 `frontend` 失败与当时尚未关闭的 D1。 |
| 2 | 2026-12-13 | 与实际 head `49eea45` 的 checks 及 [`test-report.md`](test-report.md) Revision 2 对齐：删除旧版基于 head `73ac3f4` 的过期阻断结论；改为记录 D1 已由精确 head `49eea45` 的 `frontend` attempt 3 成功关闭；保留 flaky 根因未修复的残余风险；更新发布门禁、检查项、head 证据与上线前待办；`release_mode`、回滚方案与未授权边界不变。 |

## 1. 发布范围

- MGR-06 是**文档型交付**，只修改经理手册 [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md)
  （v1.1 → v1.2），并新增 `docs/delivery/MGR-06/` 交付材料与任务契约。
- **实际交付范围为 v1.1 与 v1.2 的累计手册变化**：`main` 当前仍是 v1.0，v1.1 提交 `aef9176` 不是 `main` 的祖先；
  PR #7 的 diff 同时包含 v1.1 与 v1.2。`release` 审批覆盖 PR 完整 diff，不得被理解为只批准 v1.2 的定点修改。
- 不涉及产品代码、接口、数据模型、前端页面、迁移、workflow、bridge、分支保护或 CI 配置。
- 无数据库变更、无服务重启、无运行时配置变更；发布影响面限于文档规则。

## 2. 发布门禁与前置条件

合并前必须全部满足（`MANAGER_PLAYBOOK.md` §4.1、§5.6、§5.7、§7.2、§7.3）：

1. 用户已明确 `批准上线`；`release` 审批事件已按 `H1` 记录，绑定 [`test-report.md`](test-report.md)、
   [`release.md`](release.md) 的 SHA-256 与 `commit_sha = H1`。
2. `manifest.head_sha = H1`、状态 `RELEASE_APPROVED`；`quality_gates` 三项按静态证据链置为 `passed`。
3. `publish-stage` 形成 `H2`，且 `H2^ == H1`、`H1..H2` 只改 [`approvals.toml`](approvals.toml) 与
   [`manifest.toml`](manifest.toml)。
4. `H2` 上四个必需 checks（`backend`、`frontend`、`agent-bridge`、`delivery-gate`）全部 `SUCCESS`。
5. 四 checks 全绿后由经理标记 PR Ready；Ready 后不得再推送任何 commit。
6. 标记 Ready 后运行 `run-release-check`，通过后再 `merge-delivery`。

### 2.1 当前 head 的 checks（实际读取）

本清单编写时 PR head 为 `49eea451b0e120027237683d936a1bc9019913af`（短 SHA `49eea45`），由
`gh pr view 7`、`gh pr checks 7`、`gh run view <run> --json ...` 实际读取：

| Check | 状态 | 用时 | run / job | 判定 |
| --- | --- | --- | --- | --- |
| `backend` | `pass` | 1m43s | `49067718418` / `150933883146` | 通过 |
| `frontend` | `pass` | 58s | `49067718405` / `150934934131`（attempt 3） | 通过；D1 关闭 |
| `agent-bridge` | `pass` | 23s | `49067718434` / `150933887785` | 通过 |
| `delivery-gate` | `fail` | 11s | `49067718463` / `150933883497` | 预期未就绪失败；**未通过，不得声称 `SUCCESS`** |

- 三个代码 checks 在精确 head `49eea45` 上均为 `SUCCESS`；`delivery-gate` 的 6 个失败项
  （`manifest:status`、`quality_gate:code_review`、`quality_gate:tests`、`quality_gate:delivery_gate`、
  `gate:release`、`release:commit`）全部属于 `MANAGER_PLAYBOOK.md` §4.1 的预期未就绪集合，
  未发现哈希不匹配、契约解析失败、分支/PR 形状错误或基础设施失败（详见 [`test-report.md`](test-report.md) §4.2）。
- **D1 关闭记录**：Revision 1 在 head `73ac3f4` 上记录的 `frontend` 失败（156/156 用例通过，
  teardown 抛出 unhandled `ReferenceError: window is not defined`）已关闭——依据是精确 head `49eea45`
  上 run `49067718405` attempt 3 的 `frontend` 为 `SUCCESS`，不是“失败已消失”。
- **flaky 事实保留**：同一 head 的 attempt 1、attempt 2 仍以同一 teardown 错误失败，根因未修复；
  是否满足 §4.1 第一阶段“无已知 flaky”由经理结合 flaky 记录判定，QA 不代为判定。
- **head 会变化**：提交本清单后 PR head 将不再是 `49eea45`，经理必须在新的审批绑定 `H1` 上重新读取
  四个必需 checks，不得沿用本文的历史结果。

## 3. dry-run 发布步骤

以下步骤仅在获得 `批准上线` 后由经理执行；`release_mode = dry-run`，**不执行真实生产部署**。

1. **确认前置**：核对 §2 六项全部满足；记录 `H1 = git rev-parse HEAD` 与两份产物的 SHA-256；
   在新 `H1` 上重新读取三个代码 checks 与 `delivery-gate` 预期未就绪状态。
2. **记录审批**：写入 `release` approved 事件，`artifacts = ["test-report.md", "release.md"]`，
   `commit_sha = H1`；状态置 `RELEASE_APPROVED`；按静态证据链置 `quality_gates`。
3. **形成 `H2`**：`publish-stage` 提交 [`approvals.toml`](approvals.toml) 与 [`manifest.toml`](manifest.toml)；
   核对 `H2^ == H1` 且 `H1..H2` 只含这两个文件。
4. **等待 checks**：等待 `H2` 上四个必需 checks 全部 `SUCCESS`；任一失败即停止，按审批失效规则重新返工与审批。
5. **标记 Ready**：四 checks 全绿后由经理把 Draft PR 标记 Ready（只改 PR 状态，不产生 commit）。
6. **发布前自检**：运行 `run-release-check MGR-06`，确认本地门禁、PR head、四个必需 checks 与契约
   `verification` 全部通过。
7. **合并**：`merge-delivery MGR-06 --message ...`（squash merge，一任务一提交）。
8. **dry-run 收尾**：记录合并提交、`main` 上手册版本为 v1.2、时效复盘数据；**不执行任何真实部署命令**，
   如实标注“本轮仅 dry-run，未部署生产”。

## 4. 发布检查清单

合并前：

- [ ] 用户已明确 `批准上线`，审批覆盖 PR 完整 diff（v1.1 + v1.2）
- [ ] 审批绑定 `H1` 上 `backend`、`frontend`、`agent-bridge` 三个代码 checks 为 `SUCCESS`
      （须在提交本清单后的新 head 上重新读取；`49eea45` 的历史绿不构成新 head 的证据）
- [ ] 同一 `H1` 上 `delivery-gate` 失败项仅属预期未就绪集合，无真实失败；未声称其已 `SUCCESS`
- [ ] 经理已结合 flaky 记录判定 `frontend` 的 teardown flaky 是否满足“无已知 flaky”，并在申请包中如实说明
- [ ] [`test-report.md`](test-report.md)（Revision 2，`PASS`）、[`release.md`](release.md)（Revision 2）已落盘且哈希固定
- [ ] `quality_gates` 三项依据静态证据链置为 `passed`，非 `run-release-check` 输出
- [ ] `publish-stage` 后 `H2^ == H1`，`H1..H2` 只改 [`approvals.toml`](approvals.toml) 与 [`manifest.toml`](manifest.toml)
- [ ] `H2` 上四个必需 checks 全部 `SUCCESS`
- [ ] 四 checks 全绿后才由经理标记 Ready，Ready 后无新 commit
- [ ] Ready 后 `run-release-check` 通过，再执行 `merge-delivery`

合并后：

- [ ] PR 已 squash merge 到 `main`，`main` 手册为 v1.2
- [ ] 清理 `task/MGR-06` 远端分支（`cleanup-delivery` 作为最后一步；异常时用 `gh api` 处理并记录 `remote_method`）
- [ ] 审计使用清理前快照与交付记录，不在清理后运行 `delivery-status`
- [ ] 如实记录本轮为 dry-run，未执行真实生产部署、迁移、DNS/证书变更或客户通知

## 5. 回滚方案

- **合并前回滚**：关闭 PR #7、删除 `task/MGR-06` 分支即可；`main` 上的手册仍为 v1.0，
  其他任务、审批与 CI 不受影响。无需回滚数据或服务。
- **合并后回滚**：按治理制度新建修复任务，通过 PR `git revert <merged_commit>` 恢复；不得直接推送 `main`、
  force push 或改写历史，也不得修改 MGR-06 已记录的审批历史。
- **审批失效处理**：若合并前产物或提交发生变化（含 Ready 后新增 commit），原 `release` 审批立即失效，
  必须重新审查、测试并重新取得用户 `批准上线`，再按 §3 重走
  `H2 → 四 checks → Ready → run-release-check → merge-delivery`。
- **回滚影响面**：仅限文档规则；不涉及数据库、部署、CI 配置或安全控制。

## 6. 上线前待办

- [ ] 在本清单提交后的新 head 上重新读取四个必需 checks：确认 `backend`、`frontend`、`agent-bridge`
      为 `SUCCESS`，`delivery-gate` 仍仅为预期未就绪失败；不得沿用 `49eea45` 的历史结果。
- [ ] 经理在 `release` 审批申请包中写明：PR 完整 diff 同时包含 v1.1 与 v1.2、`main` 尚无 v1.1 基线、
      三个代码 checks 结果、`delivery-gate` 预期未就绪状态、`frontend` teardown flaky 的已知复发风险，
      以及“`H2` 四 checks 全绿才合并”的判定条件。
- [ ] 记录审批绑定 `H1` 短 SHA 与两份产物 SHA-256 前 12 位，供用户一次判断。
- [ ] 在可访问 bridge 数据的环境补证附录 C 的逐 job 精确时长（本 worktree 的 `delivery.json` 不可读），
      不得凭推测填写。

## 7. 未授权与边界

- **真实生产部署未授权**：本轮只授权合并 `main` 与发布 dry-run，`release_mode` 固定 `dry-run`。
- 不执行生产迁移、DNS/证书变更、客户通知；不声称已上线、已部署生产或已通知客户。
- QA 不决定是否上线、不执行 PR/合并/部署/GitHub 写操作，也未运行 `run-release-check`。

## 8. 残余风险

- **前端 CI flaky 根因未修复**：D1 的关闭依据是精确 head `49eea45` 上 `frontend` 最新 attempt（attempt 3）
  为 `SUCCESS`，而同一 head 的 attempt 1、attempt 2 仍以同一 teardown 错误失败；该 flaky 与 SPEC-03
  记录的两次前端 CI 失败同类，MGR-06 未修改前端，根因不在本任务范围。任何新 head 都可能再次命中，
  必须重新读取 checks，不得把“曾通过”当作当前 head 的绿。
- **PR 同时含 v1.1 与 v1.2**：若用户希望拆分交付，需先合并 v1.1 并重新确认需求与审批，届时 `H1` 覆盖面随之变化。
- **`delivery-gate` 实现依赖**：两阶段口径以当前 `tools/agent_bridge/delivery_gate.py` 为准；若未来改为 gate-aware
  模式，手册 §4.1、§5.6、§7.2/§7.3 必须同步更新。
- **证据限制**：本清单只读取当前 PR head `49eea45` 的 checks；`3102926`、`783dbbc` 的历史 check-runs 未直接读取，
  以当前 head 的等价 checks 为证据，未虚构 run 编号或结论。提交本清单后必须在新 head 上重新取证。
- **审批尚未发生**：`release` gate 尚无批准事件；本清单不构成任何审批或上线判断，`run-release-check` 未运行，
  也不声称其通过。
