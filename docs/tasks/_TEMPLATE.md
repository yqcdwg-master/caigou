# 任务契约：T02-09 示例：IAM 用户导出

> 将本文件复制为 `docs/tasks/<TASK-ID>-<slug>.md` 并替换所有示例值。顶部 HTML 注释内是机器解析的 TOML 元数据；正文是给人看的执行说明。元数据是硬边界，正文不得放宽。

<!--
# 路径规则：以 "/" 结尾的值为目录前缀，其他值为精确文件路径；forbidden_paths 优先。
task_id = "T02-09"
title = "示例：IAM 用户导出"
spec = "SPEC-02-iam-and-data-scope"
role = "dev"
phase = "implementation"
revision = 1
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/T02-09/implementation.md",
  "backend/src/caigou/api/iam_export.py",
  "backend/tests/api/test_iam_export.py",
]
forbidden_paths = [
  "docs/delivery/T02-09/requirements.md",
  "docs/delivery/T02-09/design.md",
  "docs/delivery/T02-09/code-review.md",
  "docs/delivery/T02-09/test-report.md",
  "docs/delivery/T02-09/release.md",
  "docs/delivery/T02-09/manifest.toml",
  "docs/delivery/T02-09/approvals.toml",
  "docs/tasks/",
  ".github/",
  "tools/agent_bridge/",
  "backend/migrations/versions/",
]
depends_on = ["T02-08"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(uv run:*)",
  "Bash(pnpm:*)",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git add:*)",
  "Bash(git commit:*)",
]
timeout_seconds = 3600
verification = [
  "cd backend && uv run ruff check .",
  "cd backend && uv run mypy src",
  "cd backend && uv run pytest tests/api/test_iam_export.py",
]
-->

## 背景

说明业务背景、上游 Spec、当前实现状态，以及为什么现在执行本任务。不要假设未读取的旧行为。

## 目标

按 `tasks.md` 列出本次交付的全部子任务，用可观察的结果描述目标。将整体验证命令列入 `verification`。

| 子任务编号 | 目标 | 依赖 | 修改范围 | 验证方式 |
| --- | --- | --- | --- | --- |
| Txx-yy | 待填写 | 待填写 | 待填写 | 待填写 |

## 必读

- 上游 Spec：`docs/specs/<SPEC>/spec.md`
- 执行任务：`docs/specs/<SPEC>/tasks.md`
- 经理手册：`docs/development/MANAGER_PLAYBOOK.md`
- 交付目录说明：`docs/delivery/README.md`
- 与任务相关的既有代码、测试或决策记录。

## 交付物

- 代码/文档变更清单。
- 本角色在 `docs/delivery/<TASK-ID>/` 中负责的产物，例如 Dev 的 `implementation.md`。
- 需要更新或新增的测试。
- 验证证据（命令、输出摘要、截图路径等）。

## 禁止事项

- 路径规则：`allowed_paths`/`forbidden_paths` 中以 `/` 结尾的值为目录前缀，其他值为精确文件路径；`forbidden_paths` 优先于 `allowed_paths`。
- 不修改 `allowed_paths` 之外的文件；`forbidden_paths` 优先于 `allowed_paths`。
- 不修改需求、技术方案或其他角色的交付产物。
- 复用经理创建的分支和 Draft PR。不新建分支或 PR，不推送、强推、合并或改写已发布历史。
- 不修改已应用的 Alembic 迁移；如需迁移，必须由经理在契约中显式允许。
- 不写真实令牌、生产密钥或生产配置，不连接生产数据库。
- 不声称未执行的验证通过；不得用空文件冒充完成。
- 发现角色边界或需求冲突时停止并报告，不自行扩大范围。

## 验证

从元数据的 `verification` 复制命令并实际执行。示例：

```bash
cd backend
uv run ruff check .
uv run mypy src
uv run pytest tests/api/test_iam_export.py
```

预期结果：写明通过标准；失败时必须附失败输出摘要。

## 报告格式

1. 交付编号、子任务编号与 `revision`。
2. 状态：完成 / 阻塞 / 失败。
3. 修改文件清单。
4. 实际执行的验证命令与结果（含失败输出摘要）。
5. 与已批准需求/方案的偏差及原因。
6. 未解决问题与风险。
7. Dev 提供既有 `task/<TASK-ID>` 分支、对应提交和逐项验证结果。QA 汇总验收标准覆盖情况和集成回归结果。
