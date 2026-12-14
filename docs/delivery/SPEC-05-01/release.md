# SPEC-05-01 发布清单

## 发布内容

- 幂等键、乐观锁、行锁、事务内 Outbox 与独立 Worker。

## 发布模式

- `dry-run`：本轮仅合并到 `main`，不触发真实生产部署。

## 发布步骤

1. 确认 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 四个 checks 在 `H2` 上全绿。
2. 将 Draft PR 标记为 Ready。
3. squash merge 到 `main`，一次交付形成一个提交。
4. 删除 `task/SPEC-05-01` 分支与 worktree。

## 验证与监控

- 合并后按 README 启动 Worker，观察 outbox 积压、失败数和死信。
- 无需生产部署。

## 回滚方案

- 执行 `git revert <merge-commit>` 并通过 PR 合并回滚提交；`ops` 表保留，按 TTL 清理即可。
