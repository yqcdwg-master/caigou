# MGR-08 发布清单

## 发布内容

- 治理文本统一为按交付编号（`TASK-ID`）审批、单分支、单 Draft PR、一次 squash merge。
- `MANAGER_PLAYBOOK.md` 升级 v1.3；同步 `docs/delivery/README.md`、`docs/tasks/README.md`、`_TEMPLATE.md`。
- `docs/03-采购系统MVP功能设计.md` 采购方式枚举修正为 `RFQ`。

## 发布模式

- `dry-run`：本轮仅合并到 `main`，不触发真实生产部署。

## 发布步骤

1. 确认 `backend`、`frontend`、`agent-bridge`、`delivery-gate` 四个 checks 在 `H2` 上全绿。
2. 将 Draft PR 标记为 Ready。
3. squash merge 到 `main`，一次交付形成一个提交。
4. 删除 `task/MGR-08` 分支与 worktree。

## 验证与监控

- 合并后检查 `main` 上五个治理文件与 PR diff 一致。
- 下一 Spec 按新制度创建单一交付编号和 Draft PR，验证闭环。
- 无需运行时监控。

## 回滚方案

- 执行 `git revert <merge-commit>` 并通过 PR 合并回滚提交，恢复 MGR-07 及 v1.2 文本。
