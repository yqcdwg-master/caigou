# 任务契约：SPEC-03-01 基础数据与供应商代码审查

你是受开发经理管理的 TL Claude Code 员工。本阶段只对已实现的 SPEC-03 垂直切片做独立代码审查并产出 `code-review.md`；不修改产品代码、测试、需求或设计。

<!--
task_id = "SPEC-03-01"
title = "基础数据与供应商代码审查"
spec = "SPEC-03-base-data-and-suppliers"
role = "tl"
phase = "review"
revision = 5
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
  "docs/delivery/SPEC-03-01/manifest.toml",
  "docs/delivery/SPEC-03-01/approvals.toml",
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

用户已确认需求和设计，审批绑定如下：

- 需求 SHA-256：`3bac93e330f717be2ddce50f983ff43abef2b98772f415b120d4ffcc8cf9120f`
- 设计 SHA-256：`df0051ae32211ce18b91515fd6b41e4853bea471af92062da564b0a2d6a9f947`

实现已在 `task/SPEC-03-01` 上发布：

- 后端实现：`c733237`
- 前端实现：`e04e724`

经理已独立执行并记录以下本地结果，作为审查上下文而非验收替代：

- 后端 Ruff、严格 mypy 通过；真实 PostgreSQL 全量测试 `213 passed`。
- 前端 `pnpm lint`、`pnpm typecheck`、`pnpm build` 通过；`pnpm test` 为 26 个文件、156 个测试通过。
- 已知非阻塞噪声：jsdom `getComputedStyle`、antd Drawer 弃用、一个 `act(...)` 警告。

## 目标

独立审查 `main...e04e724` 的完整 diff、`implementation.md` 与测试证据，判断实现是否满足已确认需求和设计，并给出可执行的审查结论。至少覆盖：

1. 需求/设计一致性、范围是否蔓延。
2. API 契约、分页排序、problem+json、状态码和错误字段。
3. 迁移 `20261212_0003_base.py` 的表/约束/索引/回滚安全，确认未修改 `0001`、`0002`。
4. 供应商导入的整批原子性、重复提交、并发同 `externalId`、陈旧快照和联系人同步。
5. 基础数据组织范围、越权防护、ETag/`If-Match` 乐观锁和 409 语义。
6. 权限编码、角色基线、`/me.allowedActions` 驱动 UI，禁止按角色名推断。
7. 汇率十进制字符串全链路，禁止浮点；附件范围未夹带。
8. 前端路由守卫、菜单过滤、页面错误展示和写按钮动作门禁。
9. 测试是否真实覆盖 AC-01～AC-09 与负例，是否存在跳过、空断言或只测 happy path。
10. 审计、敏感信息、日志和代码可维护性。

## 已知偏差（必须逐项判定可接受或要求返工）

`implementation.md` 报告了以下偏差，审查时必须在 `code-review.md` 中明确结论和依据：

1. 前端用响应 `version` 组装 `If-Match`，未解析响应 `ETag` 头，因为现有 `apiRequest` 不暴露响应头。
2. 导入事务根据认证依赖已开启的请求级事务复用并提交，而非无条件新建事务。
3. 基础数据状态动作发生 409 时失效列表查询并提示，不打开详情重填。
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
- `docs/delivery/SPEC-03-01/implementation.md`
- `git diff main...e04e724`
- 后端 `backend/src/caigou/platform/base/`、`backend/src/caigou/api/{suppliers,base_data,fx_rates,base_common}.py`、`backend/migrations/versions/20261212_0003_base.py`
- 前端 `frontend/src/app/{router.tsx,navigation.tsx,layout/AppLayout.tsx,auth/RequireAction.tsx}`、`frontend/src/app/pages/{SupplierListPage,SupplierImportPage,BaseDataPage,FxRatesPage}.tsx`、`frontend/src/shared/api/{suppliers,baseData,fxRates}.ts`
- 相关单元、API、集成和前端测试

## 交付物

只写 `docs/delivery/SPEC-03-01/code-review.md`，必须使用以下章节，顺序一致：

- `## 1. 审查结论`
- `## 2. 审查范围与证据`
- `## 3. 需求与设计一致性`
- `## 4. 后端正确性、安全与迁移`
- `## 5. 前端正确性、权限与错误处理`
- `## 6. 测试覆盖与质量门禁`
- `## 7. 发现`
- `## 8. 残余风险`

要求：

- `## 1. 审查结论` 必须只给出一个明确结论：`PASS` 或 `CHANGES_REQUESTED`。
- 若结论为 `PASS`，全文不得出现 `CHANGES_REQUESTED` 字样，避免门禁误判。
- 每个发现必须包含严重级别（`BLOCKER` / `MAJOR` / `MINOR` / `NIT`）、`file:line` 和证据；没有发现时写“未发现”。
- `## 2. 审查范围与证据` 必须写明审查的 commit、diff 命令、实际读过的关键文件和实际运行的命令（如运行）。
- 对“已知偏差”逐项给出可接受/需返工结论；不接受时列为发现。
- `## 6. 测试覆盖与质量门禁` 必须映射 AC-01～AC-09，指出未覆盖项；不得仅复述实现报告。

## 禁止事项

- 不修改任何产品代码、测试、fixtures、迁移、需求、设计、任务契约、Spec、workflow、bridge 或交付元数据。
- 不执行 `git add`、`git commit`、`git push`、`git merge`、`git rebase`、`git checkout` 等写操作；只读审查。
- 不运行会修改工作区或数据库状态的命令；不得连接生产环境。
- 不代替 QA 出测试报告，不决定是否上线。
- 不把经理的验证结果直接当作自己的审查证据；需要时自行抽查。
- 不声称未执行的命令通过；未运行就写“未运行”。
- 不因为“时间紧”降低结论标准。

## 验证

实际执行元数据中的两条命令，确认 `code-review.md` 非空、章节齐全且包含明确结论。另需人工自检：

- 结论与发现一致；存在 `BLOCKER`/`MAJOR` 时不得给 `PASS`。
- 每个发现都有 `file:line`，不是泛泛而谈。
- 已逐项判定 8 个已知偏差。
- AC-01～AC-09 均有覆盖结论。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 审查结论：`PASS` 或 `CHANGES_REQUESTED`。
4. 审查范围和实际执行的命令。
5. 发现数量及最高严重级别。
6. 已知偏差的逐项判定。
7. 残余风险和是否建议进入 QA。
