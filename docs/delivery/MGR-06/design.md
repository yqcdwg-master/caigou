# MGR-06 经理手册交付效率优化 技术方案

| 项目 | 内容 |
| --- | --- |
| 任务号 | MGR-06 |
| Revision | 1（对应任务契约 revision 2） |
| Spec | MGR |
| 阶段 | 技术设计（design） |
| 角色 | TL（受开发经理管理） |
| 状态 | 待用户 `确认技术方案` |
| 日期 | 2026-12-13 |
| 依据需求 | [`requirements.md`](requirements.md)（用户已 `确认需求`） |
| 目标产物 | [`MANAGER_PLAYBOOK.md`](../../development/MANAGER_PLAYBOOK.md) v1.2 |

> 本方案只设计经理手册的最终内容与验证方式，不修改手册、任务契约、代码、测试、workflow、bridge、`manifest.toml` 或 `approvals.toml`。实现由经理另建任务分派。

## 1. 方案结论

采用“单文件、定点修改、不重构”的方案：

1. 只修改 `docs/development/MANAGER_PLAYBOOK.md`，从 v1.1 升至 v1.2；`AGENTS.md`、`docs/delivery/README.md`、任务模板、workflow 和 bridge 均不改。
2. v1.1 已经覆盖 AC-01～AC-06 的大部分内容，本方案以“保留 + 精确化 + 补缺口”为主，删除项为零，避免大段重写引发规则漂移。
3. 主要调整集中在四处：`§4.1`（审批前置改为三个 gate 统一口径）、`§5.1`（阶段 0 创建任务分支与 Draft PR 骨架）、`§6.5`（bridge 四类异常改为“禁止/允许/记录”三列）、`附录 C`（补充数据来源口径）。
4. AC-02 存在一处**需求文本与现有门禁实现的冲突**，本方案给出可执行口径并列为设计审批确认项，详见 §4.2 与 §9。

## 2. 现状与差距分析

逐条对照 v1.1 与 AC，结论如下。

| AC | v1.1 现有位置 | 差距 | 处置 |
| --- | --- | --- | --- |
| AC-01 | §1.1 效率原则表、§3.1 任务编号与拆分触发条件 | 上限、拆分触发、“一任务一分支一 PR 一交付目录”均已存在；例外记录规则在 §1.1 末段 | 保留，补充交叉引用与例外记录位置，不新增数值 |
| AC-02 | §4.1 仅对 `release` 明确“四个必需 checks 在 `H1` 上全部 `SUCCESS`” | `requirements`/`design` gate 未写精确 head 检查；“任一 gate”口径缺失；未保留 SPEC-03 反例引用 | 调整 §4.1，统一三个 gate；保留反例；说明 `delivery-gate` 的阶段性语义 |
| AC-03 | §4.2 审批申请包六项 + 5 分钟；§5.0/§5.4/§5.6 有 80% 收口 | 80% 收口未在 §4.2 与 12 行限制并列；未明确适用于全部角色 | 保留六项与 5 分钟，补“全角色 80%”与 head 短 SHA |
| AC-04 | §3.2 revision 规则、§5.0 两次停止、§6.3 续作、§11 异常表 | 规则分散；缺“同一失败现象”的可判定定义与“上一会话完成到哪一步”的统一记录项 | 保留，集中到 §5.0 并让 §3.2/§6.3 引用，消除重复表述冲突 |
| AC-05 | §3.2 命令约束、§5.7 快速收尾、§6.1 预检、§6.5 快速恢复表、§11 异常表 | §6.5 只有“快速处理”，没有逐项“禁止动作/允许动作”；四类异常与 AC 编号未一一对应 | 调整 §6.5 为四行三列表；§3.2/§5.7 保留并交叉引用 |
| AC-06 | 附录 C 全量数据、§7.2 真实 GitHub 边界、§8/§13 dry-run 边界、§14 清单 | 未说明 `.agent-bridge/deliveries/SPEC-03-01/delivery.json` 在本 worktree 不可读，数据以已入库材料为准 | 保留全部数字，附录 C 增加来源与不可读说明；不删改任何失败/返工/等待事实 |

## 3. 目标结构（v1.2）

保持 v1.1 的章节骨架，避免读者重新学习手册。各章处置如下。

| 章节 | 处置 | 说明 |
| --- | --- | --- |
| §1 目的与效力、§1.1 效率原则 | 保留，微调 | 上限表不动；明确例外记录写入任务契约或交付记录 |
| §2 角色与边界、§2.1 | 保留 | 不改角色职责；不新增第五角色 |
| §3.1 任务编号与拆分 | 保留，补引用 | 拆分触发条件保持五项；补“拆分证据写入契约” |
| §3.2 任务契约 | 保留，微调 | 增加“同 revision 续作记录项”，与 §5.0 一致 |
| §3.3 分支与交付 | 调整 | 明确任务分支与 Draft PR 骨架在阶段 0 创建，Dev 在同一分支实现 |
| §4 三个审批点 | 保留 | 审批点、哈希/commit 绑定规则不变 |
| §4.1 审批前置条件 | 调整 | 三个 gate 统一精确 head 检查口径 |
| §4.2 审批申请包 | 保留，微调 | 六项固定内容与 12 行不变；补 head 短 SHA 与 80% 交叉引用 |
| §5.0 通用执行节奏 | 调整 | 集中定义 80% 收口、同 revision 续作、两次无效停止 |
| §5.1 阶段 0 | 调整 | 新增分支与 Draft PR 骨架、预检与审批绑定准备 |
| §5.2 PM 需求、§5.3 TL 方案 | 微调 | 请求 gate 前引用 §4.1，不重复正文 |
| §5.4 Dev 实现 | 微调 | 分支已存在，Dev 不再重复创建；实现提交与 PR 维护归 Dev |
| §5.5 TL 审查、§5.6 QA | 保留 | 已有精确 head 与 80% 要求 |
| §5.7 合并与收尾 | 保留，微调 | 保留四类快速收尾，禁止动作显式化 |
| §6.1～§6.4 | 保留，微调 | §6.1 预检加强制措辞 |
| §6.5 工具异常快速恢复 | 调整 | 改为四行“现象/禁止/允许/记录”表 |
| §7 分支保护与合并 | 保留 | 必需 checks 列表、strict、禁止直推均不变 |
| §8～§13 | 保留 | 状态机、审批记录、安全、dry-run 边界不变 |
| §14 落地检查清单 | 调整 | 增加 v1.2 勾选项；真实 GitHub 项保持未勾选 |
| 附录 A/B/C | 保留，附录 C 微调 | 数据不删改；补来源说明 |

## 4. 关键规则设计

### 4.1 任务切片（AC-01）

在 §3.1 保留并明确以下可判定规则：

- 单任务上限：1.5 人日、20 个变更文件、12 条 AC、1 个可独立验收的垂直切片。
- 单员工 job：30 分钟目标、45 分钟预警、超过 60 分钟必须在契约或交付记录说明不能拆分的原因。
- 拆分触发（任一命中即拆）：预计超上限、同时触及 3 个以上子系统、包含两个以上可独立验收能力、迁移/后端 API/前端页面/大规模回归中任一部分可独立交付、无法在一个审批周期闭环。
- 拆分必须在创建任务契约前完成，禁止“先开工再补拆”；拆分结果写入 `tasks.md` 与契约。
- 拆分后一任务一分支一 PR 一交付目录，禁止共用；历史 `SPEC-03-01` 只作为验证记录，不作为先例。
- 例外只允许必要验证工作（迁移演练、真实并发测试）超时，且必须记录原因，不得成为常态。

### 4.2 审批前置（AC-02）

**执行口径（需用户在设计审批时一并确认）：**

| Gate | 精确 head 上必须满足 |
| --- | --- |
| `requirements` | 分支含 `requirements.md` 的 commit 为精确 head；`backend`、`frontend`、`agent-bridge` 三个 checks 为 `SUCCESS`；`delivery-gate` 处于**预期的未就绪失败**（仅因 manifest 未到 release-ready、材料或 gate 未齐），不得包含其他错误；无 pending、无失败重跑、无已知 flaky；产物 SHA-256 已固定；经理已独立验证 |
| `design` | 同上，产物为 `design.md` |
| `release` | `H1` 上四个 checks（`backend`、`frontend`、`agent-bridge`、`delivery-gate`）全部 `SUCCESS`；产物哈希已固定；经理已独立验证并运行 `run-release-check` |

约束：

- CI 运行中、失败、等待重跑或存在未解决审查意见时，禁止请求审批；禁止要求用户“先批准、后修复”。
- 审批绑定产物哈希；`release` 另绑定 `H1`，并保留 `H1 -> H2` 元数据提交例外。
- 保留 SPEC-03 反例：2 次 `frontend` CI 失败、1 次 `release` 审批因测试修复失效。

**为什么不能字面执行“任一 gate 四个 checks 全绿”：**

- `backend`、`frontend`、`agent-bridge` 工作流只在 `pull_request` 与 `push main` 触发（`.github/workflows/backend.yml:3-6`、`frontend.yml:3-6`、`agent-bridge.yml:3-6`），因此必须有 Draft PR 才能取得精确 head 的 check 结果。
- `delivery-gate` 要求 `manifest.status` 属于 `RELEASE_APPROVED`/`MERGED`（`tools/agent_bridge/delivery_gate.py:37-38`），且要求全部材料和三个 gate 已批准；在 `requirements`/`design` 阶段必然失败。
- 在不修改 workflow/bridge 的前提下，字面口径无法执行。本方案采用 gate 分阶段口径；替代方案见 §9 风险 R1。

**阶段 0 调整：** 经理在创建契约和交付骨架后，从 `main` 创建 `task/<TASK-ID>` 并打开 Draft PR。PM/TL 产物提交到该分支，`requirements`/`design` 审批绑定当时的精确 head。Dev 在实现阶段使用同一分支和 PR；分支发布责任由 Dev 承担实现提交与 PR 状态维护，角色职责不变。

### 4.3 审批申请包（AC-03）

§4.2 保留六项固定内容并明确 12 行上限：

1. `TASK-ID`、当前 revision、gate。
2. 绑定产物名与 SHA-256 前 12 位；`release` 另附 `H1` 短 SHA；三个 gate 均附精确 head 短 SHA。
3. `git diff --stat` 摘要与 AC 覆盖结论。
4. 实际执行的测试/迁移/CI 结果；`release` 列出四个 checks 均为 `SUCCESS`，前两个 gate 列出三个代码 checks 与 `delivery-gate` 的预期状态。
5. 剩余风险、明确非目标、回滚方式。
6. 一句明确请求（如“如同意请回复 `确认技术方案`”）。

时效与收口：

- 适用 checks 转绿后 5 分钟内发出；超过 5 分钟需说明原因。
- 员工在预计用时 80% 前停止扩展实现或测试，最后 20% 用于写报告、核对 diff、整理证据。
- 80% 节点适用于 PM/TL/Dev/QA 全部角色；预算耗尽时按 §4.5 同 revision 续作。

### 4.4 预算收口、续作与停止（AC-04）

在 §5.0 集中定义，其他章节只引用：

- **80% 收口**：预计用时 80% 前停止扩展范围，完成报告与证据；不得把补证据留给下一次独立会话。
- **同 revision 续作**：因预算耗尽、会话中断或证据未写完恢复时，范围、AC、允许路径、技术边界均未变化则保持 revision，使用 `--resume-session-id` 或同 revision 续作；报告必须记录“续作原因”和“上一会话完成到哪一步”。
- **revision 提升**：范围、AC、允许路径或技术边界变化时提升 revision 并记录原因；角色变化新建 `TASK-ID`。
- **两次无效停止**：同一失败现象连续两次修复无效时，禁止第三次盲试；必须改为最小复现、缩小范围、拆任务或重新设计测试策略，并在报告中记录两次假设与证据。

### 4.5 bridge 预检与收尾恢复（AC-05）

§3.2/§6.1 保留命令约束：分派前用 bridge 同一解析器预检 `verification`；禁止 `!` 否定、复杂管道、重定向和依赖终端环境的隐式条件；否定断言用 `python3 -c` 或 `test`。

§6.5 改为四行表，每行必须有“禁止动作”和“允许动作”：

| 现象 | 禁止 | 允许 | 记录 |
| --- | --- | --- | --- |
| `verification` 含 `!`、复杂管道或重定向 | 换普通 shell 绕过门禁、把失败解释为环境问题 | 改写为 argv/`&&`/`cd`；否定断言用 `python3 -c` 或 `test`；重新预检 | 失败命令与改写后命令 |
| `merge-delivery` 返回非零 | 直接重试 merge、改写本地 `main` | 先 `gh pr view` 与 `git fetch origin`；PR 已 `MERGED` 只补 bridge/manifest 记录；仍 `OPEN` 才排查门禁或网络 | `merge_reconciliation` |
| `git ls-remote` 或远端分支删除超时 | 反复重试同一网络命令、跳过远端清理 | 用 `gh api` 读取/删除 `git/ref/heads/task/<TASK-ID>` | `remote_method` |
| `cleanup-delivery` 后状态读取异常 | 清理后继续运行 `delivery-status`、让 bridge 补建占位文档 | `cleanup-delivery` 作为最后一步；审计使用清理前快照与 `.agent-bridge/deliveries/<TASK-ID>/delivery.json`；单独修复 bridge | 清理前快照与异常现象 |

### 4.6 时效复盘与不虚构（AC-06）

- 附录 C 保留全部实测数据：13 个 bridge job、约 118 分钟、约 73 文件/13,533 行、Dev 59.7/QA 31.5/TL 23.9/PM 2.9 分钟、1 次并发缺陷返工、2 次前端 CI 失败、6 个 QA job、1 次 `release` 审批失效、约 8 小时 54 分等待。
- 增加来源说明：本 worktree 无法读取 `.agent-bridge/deliveries/SPEC-03-01/delivery.json`，数据以 [`SPEC-03-01/test-report.md`](../SPEC-03-01/test-report.md) revision 13 与附录 C 已入库记录为准；不得凭推测补数。
- 全文不得出现“已上线”“已部署生产”“已通知客户”等肯定表述；`release_mode` 固定 `dry-run`。
- 真实 CI、分支保护和 PR 仍标注为“待经理在真实仓库执行”，不得声称员工已验证。

## 5. AC 映射

### AC-01 Spec 必须拆分为可独立验收的任务切片

- 落地：§1.1 效率原则表（保留）、§3.1 拆分触发与例外（保留并补引用）、§5.1 阶段 0 检查（调整）。
- 判定：手册同时出现 1.5 人日/20 文件/12 AC、30/45/60 分钟、五项拆分触发、“一任务一分支一 PR 一交付目录”、禁止先开工后补拆。
- 验证：关键词检查 + 人工逐条核对；见 §7。
- 结论：可满足，无需改需求。

### AC-02 请求审批前必须完成精确 head 的 CI 与证据检查

- 落地：§4.1（调整）、§5.1（新增 Draft PR 骨架）、§5.2/§5.3（引用）、§5.4（分支已存在）。
- 判定：手册把精确 head 的 checks 状态写成三个 gate 的前置条件；`release` 明确四 checks 全绿；保留 2 次前端 CI 失败与 1 次 `release` 失效反例。
- 验证：关键词“精确 head”“四个必需 checks”“SUCCESS”“pending”“先批准、后修复”存在；反例存在。
- 结论：**需用户确认执行口径**。`delivery-gate` 在 release 前必然失败，本方案按 gate 分阶段执行；若用户要求字面“任一 gate 四 checks 全绿”，必须另立 bridge 任务改造 `delivery-gate`，本任务无法完成。

### AC-03 审批申请包必须在 CI 转绿后按固定结构及时发出

- 落地：§4.2（保留六项与 12 行，补 head 短 SHA）、§5.0（80% 集中定义）、§5.4/§5.6（角色内引用）。
- 判定：六项固定内容、12 行、5 分钟、80% 收口同时存在；80% 后不得扩展范围。
- 验证：关键词“12 行”“5 分钟”“80%”“SHA-256 前 12 位”存在。
- 结论：可满足。

### AC-04 同一 revision 续作与失败停止条件必须可执行

- 落地：§3.2（续作记录项）、§5.0（三条规则集中）、§6.3（恢复操作）、§11（异常表引用）。
- 判定：同 revision 续作、revision 提升条件、两次无效停止三条同时存在且互不矛盾；记录续作原因与上一会话进度。
- 验证：关键词“同一 revision”“续作原因”“上一会话完成到哪一步”“连续两次修复无效”存在。
- 结论：可满足。

### AC-05 bridge 预检与收尾异常必须有标准恢复路径

- 落地：§3.2（命令约束）、§5.7（快速收尾）、§6.1（预检）、§6.5（四行三列表）、§11（异常表）。
- 判定：四类异常分别有至少一条禁止动作和一条允许动作；不存在“重试 merge”或“清理后继续查状态”的许可。
- 验证：关键词“预检”“merge_reconciliation”“remote_method”“cleanup-delivery”“最后一步”存在；人工核对禁止/允许列。
- 结论：可满足。

### AC-06 时效复盘依据必须完整且不得虚构

- 落地：附录 C（保留并补来源）、§7.2（真实 GitHub 边界）、§8/§13（dry-run）、§14（未完成项）。
- 判定：九项实测数据齐全且与测试报告一致；无肯定性部署表述；真实仓库能力标注待执行；`release_mode = dry-run`。
- 验证：数据关键词检查 + 否定表述扫描 + 人工核对；见 §7。
- 结论：可满足。

## 6. 最小变更清单

实现任务只允许修改 `docs/development/MANAGER_PLAYBOOK.md`。按章节列出改动：

| 位置 | 动作 | 具体内容 |
| --- | --- | --- |
| 文档头表 | 调整 | 版本 v1.1 → v1.2，生效日期更新 |
| §1.1 | 保留，微调 | 上限表不变；例外记录落点写清 |
| §3.1 | 保留 | 五项拆分触发与上限不删改；补“拆分证据写入契约” |
| §3.2 | 微调 | 补同 revision 续作记录项；命令约束保留 |
| §3.3 | 调整 | 任务分支与 Draft PR 骨架在阶段 0 创建；一任务一分支一 PR 不变 |
| §4.1 | 调整 | 三个 gate 统一精确 head 口径；保留反例；说明 `delivery-gate` 阶段性语义 |
| §4.2 | 微调 | 六项与 12 行不变；补 head 短 SHA、80% 与 5 分钟 |
| §5.0 | 调整 | 集中定义 80%、同 revision 续作、两次无效停止 |
| §5.1 | 调整 | 新增第 5 步：创建分支与 Draft PR 骨架；预检 checks |
| §5.2、§5.3 | 微调 | 请求 gate 前引用 §4.1 |
| §5.4 | 微调 | 删除“Dev 从 main 创建分支”的重复动作，改为使用阶段 0 分支 |
| §5.7 | 微调 | 四类快速收尾保留；禁止动作显式化 |
| §6.1 | 微调 | 预检措辞改为强制 |
| §6.5 | 调整 | 四行“现象/禁止/允许/记录”表 |
| §14 | 调整 | 增加 v1.2 勾选项；真实 GitHub 项保持未勾选 |
| 附录 C | 微调 | 补数据来源与 `delivery.json` 不可读说明；数字不删改 |

明确不改：`AGENTS.md`、`docs/delivery/README.md`、`docs/tasks/`、`docs/specs/`、`.github/`、`tools/agent_bridge/`、`backend/`、`frontend/`、`manifest.toml`、`approvals.toml`。交付目录其他文件由对应角色负责。

## 7. 验证设计

### 7.1 本设计任务的验证（实际执行）

元数据要求的三条命令，已在本次执行：

```bash
test -s docs/delivery/MGR-06/design.md
rg -n '^### (AC-0[1-6]|AC-01～AC-06)' docs/delivery/MGR-06/design.md
rg -n 'MANAGER_PLAYBOOK|验证|回滚|风险|范围外' docs/delivery/MGR-06/design.md
```

### 7.2 实现任务应执行的验证

实现任务的 `verification` 必须是 bridge 可解析的非交互命令，建议按“静态 → 覆盖率 → diff”排序：

```bash
test -s docs/development/MANAGER_PLAYBOOK.md
rg -n '^## (1|3|4|5|6|7|14)\.|^## 附录 C' docs/development/MANAGER_PLAYBOOK.md
rg -n '1\.5 人日|20 个变更文件|12 条|30 分钟|45 分钟|60 分钟' docs/development/MANAGER_PLAYBOOK.md
rg -n '精确 head|四个必需 checks|SUCCESS|先批准、后修复' docs/development/MANAGER_PLAYBOOK.md
rg -n '12 行|5 分钟|80%|SHA-256 前 12 位' docs/development/MANAGER_PLAYBOOK.md
rg -n '同一 revision|续作原因|上一会话完成到哪一步|连续两次修复无效' docs/development/MANAGER_PLAYBOOK.md
rg -n 'merge_reconciliation|remote_method|cleanup-delivery|最后一步' docs/development/MANAGER_PLAYBOOK.md
rg -n '13 个 bridge job|118 分钟|13,533|59\.7|31\.5|23\.9|2\.9|8 小时 54 分' docs/development/MANAGER_PLAYBOOK.md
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
- `git diff --stat` 只出现 `docs/development/MANAGER_PLAYBOOK.md`。

## 8. 回滚

- **合并前**：关闭 PR、删除 `task/<TASK-ID>` 分支即可；手册仍为 v1.1，其他任务和审批不受影响。
- **合并后**：按制度新建修复任务，通过 PR `git revert <merged_commit>` 恢复 v1.1；不得直接推送 `main`、force push 或改写历史，也不得修改 MGR-06 已记录的审批历史。
- 回滚影响范围仅限文档规则；不涉及数据库、部署、CI 配置或安全控制。回滚后 `AGENTS.md` 硬规则、三个审批点和四个必需 checks 保持不变。

## 9. 风险与残余风险

| 编号 | 风险 | 影响 | 缓解 |
| --- | --- | --- | --- |
| R1 | AC-02 字面“任一 gate 四 checks 全绿”与 `delivery-gate` 实现冲突 | 若按字面执行，`requirements`/`design` 将永远无法请求审批 | 采用 gate 分阶段口径并在设计审批时确认；如用户要求字面口径，另立 bridge 任务增加 gate-aware 模式后再启用 |
| R2 | 阶段 0 由经理创建 Draft PR，可能被理解为改变 Dev 发布分支/PR 的职责 | 角色边界争议 | 手册明确经理只创建骨架，实现提交与 PR 状态维护仍归 Dev；`AGENTS.md` 不改 |
| R3 | 文档型 PR 也触发 backend/frontend 全量 CI | 每次审批前等待时间增加 | 属于既有门禁成本；拆小任务后单次改动小，CI 仍是必要证据 |
| R4 | 上限过紧，迁移演练或真实并发测试被误判超限 | 为拆分牺牲验证质量 | 保留“必要工作可超限但须记录原因”的例外，并要求例外不得常态化 |
| R5 | 同 revision 续作被滥用为无限返工 | 任务不收敛 | 同时保留 revision 提升条件与“两次无效停止” |
| R6 | bridge/收尾规则被误读为绕过门禁 | 合并或审计失真 | §6.5 明确禁止动作，只允许补记录、换通道、用快照审计 |
| R7 | 复盘数据被扩写为生产成效 | 对外表述失实 | 附录 C 固定数据与来源；否定表述检查；`release_mode = dry-run` |
| R8 | `delivery.json` 不可读，逐 job 时长无法现场复核 | 数据引用受限 | 以测试报告 revision 13 和附录 C 为准；需要精确时长时由经理在可访问环境补充核对 |
| R9 | SPEC-03 的 flaky 风险仍在 | 下一任务仍可能 CI 失败 | 精确 head 全绿、80% 收口、两次无效停止只能降低概率，不能消除 |

## 10. 范围外

- 不修改三个用户审批点、审批哈希/`H1 -> H2` 绑定、分支保护、必需 checks 和测试要求。
- 不修改产品功能、接口、数据模型、前端页面、迁移、workflow、bridge 或任务模板。
- 不重新执行或改写 SPEC-03 已合并的审批历史。
- 不执行真实生产部署、生产迁移、DNS/证书变更或客户通知；`release_mode` 固定 `dry-run`。
- 不决定是否上线；上线判断仍由用户作出。
- 不在本任务内调整 1.5 人日/20 文件/12 AC/60 分钟等数值；下一任务实测后再由经理另立优化任务。

## 11. 依赖与需确认项

1. **AC-02 执行口径**：需用户在本设计 `确认技术方案` 时一并确认；这是本方案唯一的规则解释项。
2. **阶段 0 Draft PR 骨架**：需经理确认不视为改变 `AGENTS.md` 的 Dev 职责；手册会写明实现责任仍归 Dev。
3. **实现任务分配**：建议经理新建一个文档实现任务，`allowed_paths` 仅 `docs/development/MANAGER_PLAYBOOK.md`，`forbidden_paths` 覆盖其余全部路径；由 TL 复审、QA 核对链接与命令、经理执行合并与 dry-run。
4. **后续可选任务**：若用户要求 AC-02 字面口径，另立 bridge 任务为 `delivery-gate` 增加 gate-aware 模式；该任务不在 MGR-06 范围。

## 12. 残余风险与结论

本方案不改变审批、分支和安全硬规则，只把 SPEC-03 的复盘结论固化为可核对、可执行的手册条款。除 AC-02 的分阶段口径需用户确认外，AC-01、AC-03～AC-06 均可在现有 v1.1 基础上通过定点修改满足。若用户不接受 AC-02 口径，本设计不能进入实现，需先修订需求或新增 bridge 改造任务。
