# MGR-06 发布清单（QA Revision 1）

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 1 |
| Spec | MGR |
| 阶段 | 发布准备（qa） |
| 角色 | QA（受开发经理管理） |
| 日期 | 2026-12-13 |
| 目标分支 | `task/MGR-06` → `main`（Draft PR #7） |
| `release_mode` | **`dry-run`** |
| 依据 | [`requirements.md`](requirements.md)（Revision 2）、[`design.md`](design.md)（Revision 3）、[`implementation.md`](implementation.md)（Revision 5）、[`code-review.md`](code-review.md)（Revision 4，`PASS`）、[`test-report.md`](test-report.md) |

> 本清单只描述发布范围、dry-run 步骤、检查项与回滚方案，供经理在获得用户 `批准上线` 后执行。
> **真实生产部署不在本任务授权范围内**：本轮“批准上线”仅授权合并 `main` 与执行发布 dry-run，
> 不触发真实生产部署、生产迁移、DNS/证书变更或客户通知。QA 不决定是否上线。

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

> **当前阻断项**：截至本清单编写时，PR head `73ac3f4` 的 `frontend` check 为 `FAILURE`
> （详见 [`test-report.md`](test-report.md) §4）。在该 check 转为 `SUCCESS` 前，第 4 项不成立，
> **不得请求 `release` 审批，也不得合并**。

## 3. dry-run 发布步骤

以下步骤仅在获得 `批准上线` 后由经理执行；`release_mode = dry-run`，**不执行真实生产部署**。

1. **确认前置**：核对 §2 六项全部满足；记录 `H1 = git rev-parse HEAD` 与两份产物的 SHA-256。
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
- [ ] `H1` 上 `backend`、`frontend`、`agent-bridge` 三个代码 checks 为 `SUCCESS`
- [ ] `delivery-gate` 失败项仅属预期未就绪集合，无真实失败
- [ ] [`test-report.md`](test-report.md)、[`release.md`](release.md) 已落盘且哈希固定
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

- [ ] 关闭 [`test-report.md`](test-report.md) §7.1 的 D1：使 `frontend` check 在精确 head 上转为 `SUCCESS`
      （重跑或新 head），并复核 `delivery-gate` 仍仅为预期未就绪失败。
- [ ] 经理在 `release` 审批申请包中写明：PR 完整 diff 同时包含 v1.1 与 v1.2、`main` 尚无 v1.1 基线、
      三个代码 checks 结果、`delivery-gate` 预期未就绪状态、`H2` 四 checks 全绿才合并的判定条件。
- [ ] 记录 `H1` 短 SHA 与两份产物 SHA-256 前 12 位，供用户一次判断。
- [ ] 在可访问 bridge 数据的环境补证附录 C 的逐 job 精确时长（本 worktree 的 `delivery.json` 不可读），
      不得凭推测填写。

## 7. 未授权与边界

- **真实生产部署未授权**：本轮只授权合并 `main` 与发布 dry-run，`release_mode` 固定 `dry-run`。
- 不执行生产迁移、DNS/证书变更、客户通知；不声称已上线、已部署生产或已通知客户。
- QA 不决定是否上线、不执行 PR/合并/部署/GitHub 写操作，也未运行 `run-release-check`。

## 8. 残余风险

- **D1 未关闭前不可发布**：`frontend` 失败与 SPEC-03 记录的前端 flaky 同类；MGR-06 未修复该根因，
  规则只能降低复发概率。
- **PR 同时含 v1.1 与 v1.2**：若用户希望拆分交付，需先合并 v1.1 并重新确认需求与审批，届时 `H1` 覆盖面随之变化。
- **`delivery-gate` 实现依赖**：两阶段口径以当前 `tools/agent_bridge/delivery_gate.py` 为准；若未来改为 gate-aware
  模式，手册 §4.1、§5.6、§7.2/§7.3 必须同步更新。
- **证据限制**：`3102926` 的历史 check-runs 未直接读取；以当前 PR head `73ac3f4` 的等价 checks 为证据，
  未虚构 run 编号或结论。
