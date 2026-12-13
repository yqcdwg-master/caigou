# MGR-07 发布清单

## 发布内容

- `AGENTS.md` 治理模式修订（四阶段单 agent 开发）。

## 发布模式

- `dry-run`：本轮仅合并到 `main`，不触发真实生产部署。

## 发布步骤

1. 确认 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 四个 checks 通过。
2. 将 Draft PR 标记为 Ready。
3. squash merge 到 `main`，一任务形成一个提交。
4. 删除 `task/MGR-07` 分支。

## 验证与监控

- 合并后检查 `main` 上 `AGENTS.md` 内容与 PR diff 一致。
- 无需运行时监控。

## 回滚方案

- 执行 `git revert <merge-commit>` 并通过 PR 合并回滚提交。
