# 任务契约：SPEC-03-01 基础数据与供应商 QA 测试与发布准备

你是受开发经理管理的 QA Claude Code 员工。本阶段独立验证已通过代码审查的 SPEC-03-01 实现，产出测试报告和发布清单；不修改生产代码、需求或设计，不决定是否上线。

<!--
task_id = "SPEC-03-01"
title = "基础数据与供应商 QA 测试与发布准备"
spec = "SPEC-03-base-data-and-suppliers"
role = "qa"
phase = "qa"
revision = 8
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/test-report.md",
  "docs/delivery/SPEC-03-01/release.md",
  "backend/tests/",
  "frontend/src/test/",
]
forbidden_paths = [
  "backend/src/",
  "backend/migrations/",
  "frontend/src/app/",
  "frontend/src/shared/",
  ".github/",
  "docs/tasks/",
  "docs/specs/",
  "docs/development/",
  "docs/delivery/SPEC-03-01/requirements.md",
  "docs/delivery/SPEC-03-01/design.md",
  "docs/delivery/SPEC-03-01/implementation.md",
  "docs/delivery/SPEC-03-01/code-review.md",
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
timeout_seconds = 7200
verification = [
  "test -s docs/delivery/SPEC-03-01/test-report.md",
  "test -s docs/delivery/SPEC-03-01/release.md",
  "python3 -c \"from pathlib import Path; t=Path('docs/delivery/SPEC-03-01/test-report.md').read_text(encoding='utf-8'); hs=['## 1. 测试环境与提交','## 2. 测试范围','## 3. 验收标准覆盖','## 4. 自动化与回归结果','## 5. 缺陷与风险','## 6. 结论与建议']; missing=[h for h in hs if h not in t]; assert not missing, missing; r=Path('docs/delivery/SPEC-03-01/release.md').read_text(encoding='utf-8'); rh=['## 1. 发布前检查','## 2. Dry-run 步骤','## 3. 回滚方案','## 4. 监控与责任人','## 5. 上线建议']; rmissing=[h for h in rh if h not in r]; assert not rmissing, rmissing; assert 'dry-run' in r.lower(); print('qa artifacts OK')\"",
]
-->

## 背景

SPEC-03-01 已完成实现和 TL 复审：

- 需求 SHA-256：`3bac93e330f717be2ddce50f983ff43abef2b98772f415b120d4ffcc8cf9120f`
- 设计 SHA-256：`df0051ae32211ce18b91515fd6b41e4853bea471af92062da564b0a2d6a9f947`
- 后端实现：`c733237`
- 前端实现：`e04e724`
- 并发修复：`71b7fa5`
- TL 复审 `PASS`：`a0c3f4a`

TL 复审结论：无未解决 BLOCKER/MAJOR；剩余 MINOR/NIT 为测试同步条件、辅助函数命名和加锁前置条件文档，不阻塞。首次审查遗漏的基础数据并发丢失更新已由 `71b7fa5` 修复，新增真实 PostgreSQL 并发用例经理独立复跑 `3 passed`。

## 目标

1. 在目标 commit `a0c3f4a`（若 head 仅为其后元数据提交，以实际代码提交为准）上独立复跑后端和前端全量门禁。
2. 按需求 AC-01～AC-09 设计并执行测试，记录用例、环境、实际结果和证据。
3. 重点验证：
   - 供应商导入成功、重复提交、结构错误零写入、422 逐行错误；
   - 供应商状态文字与风险、组织参数不可覆盖；
   - 基础数据编码/组织范围/停用识别；
   - 基础数据编辑与启停的并发锁：恰好一个成功、失败方 409、版本只 +1、无业务审计；
   - 汇率十进制字符串精度、无附件、重复登记；
   - 未授权 403/404、入口隐藏和拒绝审计；
   - 前端路由守卫、动作按钮、problem+json 展示、409 刷新。
4. 产出 `test-report.md`：
   - 测试环境与 commit SHA；
   - 测试范围和方法；
   - AC-01～AC-09 映射；
   - 自动化命令与实际输出/计数；
   - 回归范围与结果；
   - 缺陷、严重级别、复现步骤；
   - 未覆盖项与残余风险；
   - 明确的测试结论（通过/不通过）和建议，但不决定上线。
5. 产出 `release.md`：
   - 发布前检查清单；
   - 本地 dry-run 步骤和预期结果；
   - 迁移升级/回滚演练；
   - 回滚触发条件、步骤、验证；
   - 监控项和责任人（角色，不写真实人名）；
   - go/no-go 建议（不是决定）。
6. 如需补测试，只可在 `backend/tests/` 或 `frontend/src/test/` 增加测试/夹具；不得修改生产代码、迁移或页面。

## 必读

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md` §5.6、§10、§13
- `docs/specs/SPEC-03-base-data-and-suppliers/spec.md`
- `docs/delivery/SPEC-03-01/requirements.md`
- `docs/delivery/SPEC-03-01/design.md` §3～§8
- `docs/delivery/SPEC-03-01/implementation.md`
- `docs/delivery/SPEC-03-01/code-review.md`
- `README.md` 的测试与验证命令；`backend/README.md` 的测试环境说明
- `backend/tests/integration/test_base_concurrency.py`
- 前端 `package.json`、现有测试与 MSW handlers

## 交付物

- `docs/delivery/SPEC-03-01/test-report.md`（必须使用元数据校验的 6 个章节）
- `docs/delivery/SPEC-03-01/release.md`（必须使用元数据校验的 5 个章节，明确 `dry-run`）
- 可选：`backend/tests/`、`frontend/src/test/` 下的补充测试或夹具

## 禁止事项

- 不修改生产代码、迁移、页面、API client、权限、需求、设计、实现报告、代码审查、任务契约、Spec、workflow、bridge 或交付元数据。
- 不执行 `git add`、`git commit`、`git push`、`git merge`、`git rebase`、`git checkout` 等写操作。
- 不连接或修改生产环境、生产数据库；不得执行真实部署、DNS/证书/配置变更。
- 不把 `release_mode` 改为真实发布；本轮固定 `dry-run`。
- 不用空测试、跳过测试或未执行命令冒充通过；记录命令、计数、警告和失败。
- 不决定是否上线；只给 go/no-go 建议。
- 不降低门槛：任何 BLOCKER/MAJOR 缺陷必须明确列为不通过。

## 验证

实际执行元数据中的三条命令。另需实际运行（或明确记录未运行及原因）：

- 后端 Ruff、严格 mypy、全量 pytest（真实 PostgreSQL 测试库）；
- 前端 `pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build`；
- 基础数据并发测试、导入并发/幂等测试；
- 迁移升级/回滚 dry-run。

若 worktree 依赖缺失，可使用主仓库已安装依赖的等价 `uv run --directory ... --no-sync` 或 `pnpm install --frozen-lockfile`；不得修改依赖版本或 lockfile。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 测试环境与目标 commit。
4. 实际执行的命令与结果（含计数、警告、失败）。
5. AC-01～AC-09 覆盖表。
6. 缺陷清单及严重级别。
7. dry-run 与回滚结果。
8. 测试结论与 go/no-go 建议。
