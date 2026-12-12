# 仓库贡献指南

本仓库采用“开发经理 + 四角色员工”治理。Codex 是开发经理；PM、TL、Dev、QA 是四个独立的 Claude Code 员工角色。任何角色不得代替另一角色做决定。

## 制度入口

| 内容 | 入口 |
| --- | --- |
| 经理手册：完整流程、审批、bridge、分支保护、交付状态机 | [`docs/development/MANAGER_PLAYBOOK.md`](docs/development/MANAGER_PLAYBOOK.md) |
| 任务契约索引与模板 | [`docs/tasks/README.md`](docs/tasks/README.md)、[`docs/tasks/_TEMPLATE.md`](docs/tasks/_TEMPLATE.md) |
| 交付目录、`manifest.toml`、`approvals.toml` | [`docs/delivery/README.md`](docs/delivery/README.md) |
| 任务桥 CLI/MCP | [`tools/agent_bridge/README.md`](tools/agent_bridge/README.md) |
| Spec 与验收证据 | [`docs/specs/`](docs/specs/) |
| 工程启动、测试与验证命令 | [`README.md`](README.md) |

## 角色硬规则

| 角色 | 只做 | 不得做 |
| --- | --- | --- |
| 经理（Codex） | 创建任务契约、分派与监控、审查 diff、记录审批、合并与清理 | 代替 PM/TL/Dev/QA 做专业决定；把员工“完成”当作验收通过 |
| PM | 需求、用户故事、验收标准、任务拆分、风险 | 技术方案、写代码 |
| TL | 技术方案、接口/数据设计、技术拆分、代码审查、质量门禁 | 改变业务优先级 |
| Dev | 按已批准方案实现代码、单元测试、Bug 修复；发布 `task/<TASK-ID>` 分支和 Draft PR | 修改需求；推送 `main`；强推；绕过 TL/QA |
| QA | 测试用例、自动化/回归测试、测试报告、发布清单、回滚方案 | 决定是否上线 |

## 审批硬规则

用户只有三个审批点：

1. `确认需求`
2. `确认技术方案`
3. `批准上线`

经理只能在用户明确确认后记录审批；沉默、推测、表情或“继续”不构成审批。审批与产物 SHA-256 及 commit 绑定，产物或提交变化即失效，必须重新确认。

## 分支与交付硬规则

- `main` 只能通过 PR 合并；必须通过 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 检查；禁止直接推送、强推和删除；管理员同样受约束。
- 每任务一个 `task/<TASK-ID>` 分支和一个 Draft PR；PR 使用 squash merge，一任务在 `main` 上形成一个提交。
- 每个交付必须落盘到 `docs/delivery/<TASK-ID>/`，至少包含 `manifest.toml`、`requirements.md`、`design.md`、`implementation.md`、`code-review.md`、`test-report.md`、`release.md`、`approvals.toml`。
- 本轮“批准上线”只授权合并 `main` 和执行发布 dry-run，不触发真实生产部署。
- bridge 不可用时停止分派并先修复 bridge；不得绕过制度直接实现产品代码。

## 工程与安全硬规则

- Python 3.12、Ruff（行宽 100）、严格 mypy；TypeScript 严格类型、ESLint；命令见 [`README.md`](README.md)。
- UI 权限只能来自 `/me.allowedActions`，不得根据角色名称推断。
- 浏览器令牌只能存于 `sessionStorage`，不得写入 `localStorage`。
- 禁止提交 `.env`、令牌、生产密钥或 `.agent-bridge/` 数据；Dex 静态用户仅限本地开发；`seed_dev` 禁止在生产执行。
- 不修改已应用的 Alembic 迁移；新增变更必须创建 revision。
