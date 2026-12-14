# 仓库贡献指南

本仓库采用“开发经理 + 四阶段开发”治理。Codex（本 agent）负责完整交付。**按 Spec 统一审批和合并，按子任务实现和验证。** 同一 Spec 默认只建一个 Draft PR，完成全部子任务后一次 squash merge。

## 制度入口

| 内容 | 入口 |
| --- | --- |
| 经理手册：完整流程、审批、四阶段、分支保护、交付状态机 | [`docs/development/MANAGER_PLAYBOOK.md`](docs/development/MANAGER_PLAYBOOK.md) |
| 任务契约索引与模板 | [`docs/tasks/README.md`](docs/tasks/README.md)、[`docs/tasks/_TEMPLATE.md`](docs/tasks/_TEMPLATE.md) |
| 交付目录、`manifest.toml`、`approvals.toml` | [`docs/delivery/README.md`](docs/delivery/README.md) |
| 任务桥 CLI/MCP（可选分派、交付门禁） | [`tools/agent_bridge/README.md`](tools/agent_bridge/README.md) |
| Spec 与验收证据 | [`docs/specs/`](docs/specs/) |
| 工程启动、测试与验证命令 | [`README.md`](README.md) |

## 阶段硬规则

新特性按 PM → TL → Dev → QA 顺序推进，Dev 完成后须经 TL 代码审查通过才能进入 QA。任何阶段不得跳过。

- Codex 负责经理、PM 和 TL 工作。Dev 和 QA 可分别由 Codex 执行或交给 Claude Code 员工，两阶段可独立选择。
- 分派时写明子任务、允许路径、工具、验证命令和应交产物。Dev 与 QA 分开交接，员工不得自行验收、记录审批或合并。Codex 必须独立检查 diff、复跑验证并核对证据。
- bridge 分派可选。启用后若不可用，暂停相应分派并先修复。无论是否分派，交付门禁均须执行。

| 阶段 | 只做 | 不得做 |
| --- | --- | --- |
| 经理（Codex） | 创建任务契约、编排四阶段、管理分支和 PR、审查 diff、记录审批、合并与清理 | 代替用户审批、把“阶段完成”当作验收通过 |
| PM | 需求、用户故事、验收标准、任务拆分、风险 | 技术方案、写代码 |
| TL | 技术方案、接口/数据设计、技术拆分、代码审查、质量门禁 | 改变业务优先级 |
| Dev | 在既有交付分支按已批准方案实现代码、单元测试、Bug 修复，逐项记录结果 | 修改需求或方案、另开 PR、推送 `main`、强推、绕过 TL/QA |
| QA | 测试用例、自动化/回归测试、测试报告、发布清单、回滚方案 | 决定是否上线 |

## 审批硬规则

每次交付汇总全部子任务，用户只在以下三个审批点确认，子任务不重复申请。

1. `确认需求`
2. `确认技术方案`
3. `批准上线`

经理只能在用户明确确认后记录审批；沉默、推测、表情或“继续”不构成审批。审批与产物 SHA-256 及 commit 绑定，产物或提交变化即失效，必须重新确认。

## 分支与交付硬规则

- `main` 只能通过 PR 合并；必须通过 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 检查；禁止直接推送、强推和删除；管理员同样受约束。
- `TASK-ID` 标识整次交付。经理在立项时创建一份 `docs/tasks/<TASK-ID>-<slug>.md` 契约、一个 `task/<TASK-ID>` 分支和一个 Draft PR。后续阶段和返工复用该 PR，禁止逐子任务执行 `gh pr create` 或合并。
- 在 Spec 的 `tasks.md` 按子任务记录范围、依赖、状态和验证证据。允许分次提交，子任务无需独立分支、契约或交付目录。TL 审查完整 diff，QA 覆盖各项验收标准和集成回归，全部通过后才可申请 `批准上线`。
- SPEC-04 的 `T04-01`～`T04-03` 已合并，保留历史记录。`T04-04` 和 `T04-05` 共用交付编号 `SPEC-04-01`，只开一个 PR、合并一次。
- 每个交付必须落盘到 `docs/delivery/<TASK-ID>/`，至少包含 `manifest.toml`、`requirements.md`、`design.md`、`implementation.md`、`code-review.md`、`test-report.md`、`release.md`、`approvals.toml`。
- 本轮“批准上线”只授权合并 `main` 和执行发布 dry-run，不触发真实生产部署。

## 工程与安全硬规则

- Python 3.12、Ruff（行宽 100）、严格 mypy；TypeScript 严格类型、ESLint；命令见 [`README.md`](README.md)。
- UI 权限只能来自 `/me.allowedActions`，不得根据角色名称推断。
- 浏览器令牌只能存于 `sessionStorage`，不得写入 `localStorage`。
- 禁止提交 `.env`、令牌、生产密钥或 `.agent-bridge/` 数据；Dex 静态用户仅限本地开发；`seed_dev` 禁止在生产执行。
- 不修改已应用的 Alembic 迁移；新增变更必须创建 revision。
