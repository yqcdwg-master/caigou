# MGR-08 技术方案

## 方案

纯文档修订，不涉及代码、CI 或 bridge：

1. `AGENTS.md`
   - 首段说明“按 Spec 统一审批和合并，按子任务实现和验证”，同一 Spec 默认一个 Draft PR、一次 squash merge。
   - 阶段硬规则：Codex 负责经理/PM/TL；Dev、QA 可自行执行或限权委派；bridge 可选。
   - 分支与交付硬规则：`TASK-ID` 标识整次交付；Spec `tasks.md` 记录子任务状态与证据；TL 审查完整 diff、QA 覆盖集成回归。
2. `docs/development/MANAGER_PLAYBOOK.md`（v1.2 → v1.3）
   - 任务编号、拆分阈值改为按子任务计算，交付编号固定。
   - 阶段 3/4/5 合并为“交付内实现 → TL 审查 → QA 验收”，子任务分次提交。
   - 合并规则改为一次交付一个分支、一个 PR、一次 squash merge。
3. `docs/delivery/README.md`：一次交付一个目录，子任务共用产物与三个审批点。
4. `docs/tasks/README.md`：保存交付主契约；Dev/QA 可自行执行或委派；员工不得创建或合并 PR。
5. `docs/tasks/_TEMPLATE.md`：目标改为子任务表；删除员工自行建分支/PR 的工具权限；禁止事项改为复用经理分支与 Draft PR。
6. `docs/03-采购系统MVP功能设计.md`：`COMPETITIVE_QUOTATION` → `RFQ`。

## 兼容性

- 审批点数量、审批绑定方式（产物 SHA-256 + commit）、分支保护、四个必需 checks、交付目录必需文件均不变。
- 已合并的 MGR-01～MGR-07、SPEC-04-01 历史交付与审批记录不回改。
- 既有任务契约（含旧 `role` 字段）保持可读；新契约使用 `_TEMPLATE.md` 新格式。

## 测试策略

- 对每个修订文件执行 `rg` 关键表述断言，确认旧制度措辞不再出现在生效规则中。
- 人工核对五个治理文档之间的口径一致（交付编号、PR 数量、审批次数、委派边界）。
- 由 delivery-gate CI 校验本交付材料完整性；`backend`、`frontend`、`agent-bridge` 确认无代码影响。

## 回滚

- `git revert <merge-commit>` 恢复 MGR-07 及 v1.2 文本；`docs/03` 枚举修正可单独 revert。
