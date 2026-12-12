# 任务契约：SPEC-03-01 基础数据与供应商复审

你是受开发经理管理的 TL Claude Code 员工。本次对并发修复后的新提交做完整复审，并覆盖此前遗漏的乐观锁丢失更新；只写 `code-review.md`，不修改产品代码。

<!--
task_id = "SPEC-03-01"
title = "基础数据与供应商复审"
spec = "SPEC-03-base-data-and-suppliers"
role = "tl"
phase = "review"
revision = 7
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/code-review.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "docs/tasks/",
  "docs/specs/",
  "docs/development/",
  "docs/delivery/SPEC-03-01/requirements.md",
  "docs/delivery/SPEC-03-01/design.md",
  "docs/delivery/SPEC-03-01/implementation.md",
  "docs/delivery/SPEC-03-01/test-report.md",
  "docs/delivery/SPEC-03-01/release.md",
  "tools/agent_bridge/",
]
depends_on = ["SPEC-02"]
allowed_tools = [
  "Read",
  "Write",
  "Edit",
  "Glob",
  "Grep",
  "Bash(git status:*)",
  "Bash(git diff:*)",
  "Bash(git log:*)",
  "Bash(git show:*)",
  "Bash(rg:*)",
  "Bash(python3:*)",
  "Bash(pnpm:*)",
  "Bash(uv run:*)",
]
timeout_seconds = 5400
verification = [
  "test -s docs/delivery/SPEC-03-01/code-review.md",
  "python3 -c \"from pathlib import Path; t=Path('docs/delivery/SPEC-03-01/code-review.md').read_text(encoding='utf-8'); hs=['## 1. 审查结论','## 2. 审查范围与证据','## 3. 需求与设计一致性','## 4. 后端正确性、安全与迁移','## 5. 前端正确性、权限与错误处理','## 6. 测试覆盖与质量门禁','## 7. 发现','## 8. 残余风险']; missing=[h for h in hs if h not in t]; assert not missing, missing; assert ('PASS' in t) or ('CHANGES_REQUESTED' in t), '缺少明确结论'; print('review structure OK')\"",
]
-->

## 背景

首次审查（revision 5）给出 `PASS`，但经理独立复核发现基础数据编辑/启停存在并发丢失更新：

- 两个请求同时读到版本 `1`，都通过版本检查并提交；
- 后提交者覆盖先提交者，最终版本只到 `2`；
- 409 `VERSION_CONFLICT` 的“不静默覆盖”契约被破坏；
- 经理已用真实 PostgreSQL 复现，旧并发测试缺失。

Dev 已按 revision 6 契约修复并发布：

- 修复提交：`71b7fa5`（`fix(base): serialize base data version checks`）
- 新增 `BaseRepository.lock_base_entity`，在对象级组织范围检查后执行 `SELECT ... FOR UPDATE` + `populate_existing()`，再校验版本；
- 编辑与状态动作均改用该路径；
- 新增 `backend/tests/integration/test_base_concurrency.py`：并发编辑、并发状态动作、越权不持锁三条真实 PostgreSQL 用例。

经理已独立复跑：

- Ruff 通过；
- 严格 mypy 通过，46 个源文件；
- 并发测试 `3 passed`；
- 后端全量测试通过（Dev 报告 `216 passed`；经理运行退出码 0，输出因 `-qq` 未打印计数）。

## 目标

对 `main...71b7fa5` 做完整复审，重新判定是否可以 `PASS`。必须重点验证：

1. 行锁是否确实覆盖“读取版本 → 校验 → 写入 → 提交”的竞态窗口；
2. `populate_existing()` 是否确保 ORM 身份映射读取到最新已提交版本；
3. 编辑与启停两条路径是否都修复，是否有一处遗漏；
4. 并发失败方是否返回 409 语义、读取正确的 `currentVersion`，且不写业务审计；
5. 组织范围检查是否仍在持锁前执行，越权行为是否保持 404；
6. 新增并发测试是否真能区分旧/新实现，是否依赖固定 `sleep`、是否可能假通过；
7. 修复是否引入死锁、长时间持锁或 API/前端契约变化；
8. 首次审查的 8 项偏差是否仍判定合理；
9. 全量代码、迁移、权限、审计和测试覆盖是否仍满足需求/设计。

## 已知偏差（逐项判定）

1. 前端用响应 `version` 组装 `If-Match`，未解析响应 `ETag` 头。
2. 导入复用认证依赖已开启的请求级事务并提交。
3. 基础数据状态动作 409 时失效列表查询并提示，不打开详情重填。
4. 供应商详情抽屉额外展示编码、外部 ID、统一编码、版本和同步时间。
5. 菜单动作过滤只应用于 SPEC-03 新增菜单项，既有 IAM 菜单保持原行为。
6. 文件选择使用原生 `<input type="file">`，未使用 antd `Upload`。
7. 汇率登记请求体不发送 `attachmentId`（设计文字为固定 `null`）。
8. 基础数据列表/详情使用 `response_model_exclude_none=True` 省略不适用字段。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md` §5.5、§9、§10
- `docs/specs/SPEC-03-base-data-and-suppliers/spec.md`
- `docs/delivery/SPEC-03-01/requirements.md`
- `docs/delivery/SPEC-03-01/design.md` §2～§7
- `docs/delivery/SPEC-03-01/implementation.md`，尤其第 8 节
- `git diff main...71b7fa5`
- `backend/src/caigou/platform/base/{repository,service}.py`
- `backend/tests/integration/test_base_concurrency.py`
- 首次审查 `code-review.md` 作为历史输入，但不得沿用其结论

## 交付物

只写 `docs/delivery/SPEC-03-01/code-review.md`，覆盖首次审查内容，章节顺序：

- `## 1. 审查结论`
- `## 2. 审查范围与证据`
- `## 3. 需求与设计一致性`
- `## 4. 后端正确性、安全与迁移`
- `## 5. 前端正确性、权限与错误处理`
- `## 6. 测试覆盖与质量门禁`
- `## 7. 发现`
- `## 8. 残余风险`

要求：

- 结论只能是 `PASS` 或 `CHANGES_REQUESTED`。
- 若结论为 `PASS`，全文不得出现 `CHANGES_REQUESTED` 字样。
- 每个发现必须包含严重级别（`BLOCKER` / `MAJOR` / `MINOR` / `NIT`）、`file:line` 和证据；没有发现时写“未发现”。
- 必须单独写明“首次审查遗漏的并发缺陷”的复审结论，以及新测试是否能捕获旧实现。
- AC-01～AC-09 必须映射覆盖证据。
- 若仍有 `BLOCKER`/`MAJOR`，不得给 `PASS`。

## 禁止事项

- 不修改任何产品代码、测试、fixtures、迁移、需求、设计、任务契约、Spec、workflow、bridge 或交付元数据。
- 不执行 `git add`、`git commit`、`git push`、`git merge`、`git rebase`、`git checkout` 等写操作。
- 不运行会修改工作区或数据库状态的命令；不得连接生产环境。
- 不代替 QA 出测试报告，不决定是否上线。
- 不把经理的验证结果直接当作自己的证据；需要时自行抽查。
- 不声称未执行的命令通过。

## 验证

实际执行元数据中的两条命令，确认章节齐全且包含明确结论。另需人工自检：

- 行锁修复在 PostgreSQL `READ COMMITTED` 下成立；
- 并发编辑与并发状态动作都只有一个成功；
- 失败方无业务审计、版本只增加一次；
- 8 项已知偏差逐项判定；
- AC-01～AC-09 均有覆盖结论。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 审查结论：`PASS` 或 `CHANGES_REQUESTED`。
4. 审查范围与实际执行的命令。
5. 并发缺陷复审结论与新测试有效性判断。
6. 发现数量及最高严重级别。
7. 残余风险和是否建议进入 QA。
