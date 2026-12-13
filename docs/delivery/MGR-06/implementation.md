# MGR-06 实现报告

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 3 |
| Spec | MGR |
| 阶段 | implementation |
| 角色 | Dev（受开发经理管理） |
| 日期 | 2026-12-13 |
| 依据 | [`requirements.md`](requirements.md)、[`design.md`](design.md) |
| 目标产物 | [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) v1.2 |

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
