# 任务契约：SPEC-03-01 基础数据与供应商技术方案

你是受开发经理管理的 TL Claude Code 员工。本阶段只产出技术方案与评审门禁，不写产品代码、测试代码或需求。

<!--
task_id = "SPEC-03-01"
title = "基础数据与供应商技术方案"
spec = "SPEC-03-base-data-and-suppliers"
role = "tl"
phase = "design"
revision = 2
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/design.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "docs/tasks/",
  "docs/specs/",
  "docs/development/",
  "docs/delivery/SPEC-03-01/requirements.md",
  "docs/delivery/SPEC-03-01/implementation.md",
  "docs/delivery/SPEC-03-01/code-review.md",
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
  "Bash(rg:*)",
  "Bash(python3:*)",
]
timeout_seconds = 3000
verification = [
  "test -s docs/delivery/SPEC-03-01/design.md",
  "python3 -c \"from pathlib import Path; t=Path('docs/delivery/SPEC-03-01/design.md').read_text(encoding='utf-8'); hs=['## 1. 方案概述','## 2. 数据设计','## 3. API 设计','## 4. 权限与数据范围','## 5. 事务、幂等与审计','## 6. 前端设计','## 7. 测试策略','## 8. 迁移与回滚','## 9. 风险与开放问题']; missing=[h for h in hs if h not in t]; assert not missing, missing\"",
]
-->

## 背景

PM 已产出 `docs/delivery/SPEC-03-01/requirements.md`，用户已明确回复 `确认需求`，审批绑定 SHA-256：
`3bac93e330f717be2ddce50f983ff43abef2b98772f415b120d4ffcc8cf9120f`。

SPEC-03 交付供应商名单快照、类别、计量单位、币种、手工汇率依据、交付地点，以及对应权限、审计、前端查询/维护和迁移测试。SPEC-02 已提供 OIDC、组织/部门、角色、`/me.allowedActions`、数据范围和审计基础。

## 目标

产出一份可由用户确认的 `design.md`，必须让 Dev 能直接实现并让 QA 能复现验收，至少包括：

1. 方案概述、备选方案与取舍。
2. `base` schema 表、字段、约束、索引、迁移 revision、ORM/模块边界。
3. 供应商列表/导入、类别/单位/币种/地点查询维护、手工汇率查询/登记的完整 API 契约。
4. 权限编码、角色基线授权、组织数据范围与越权防护。
5. 供应商导入事务、按 `externalId` 安全重试、并发冲突、审计和失败处理。
6. 前端路由、页面、动作门禁、十进制字符串处理和错误展示。
7. 单元、集成、API、前端和真实 PostgreSQL 测试策略。
8. 升级、回滚、种子、兼容性和发布 dry-run 边界。

## 用户已确认的需求口径

以下为经理根据用户在需求审批时接受的建议记录的业务口径；TL 不得改变：

- Q1：成本中心、项目/预算主数据不纳入 SPEC-03，留给后续 Spec。
- Q2：供应商名单全局共享；类别和交付地点按组织归属。客户端参数不得扩大服务端授权范围。
- Q3：基础数据维护写操作仅系统管理员；采购员、采购负责人和审计用户按读取权限只读。
- Q4：汇率依据附件暂不实现；本 Spec 只登记文字来源、汇率日期和必要元数据，SPEC-04 后接入附件。
- Q5：供应商状态业务值采用 `ACTIVE`、`INACTIVE`、`BLACKLISTED`；`INACTIVE` 不得用于新邀请，`BLACKLISTED` 不得用于邀请和授标。状态是导入时快照，历史记录保留。
- Q6：本 Spec 先定义标准 JSON 导入契约，不等待外部 CSV 文件格式；适配器可在后续集成 Spec 增加。

## 必读

- `AGENTS.md`
- `docs/07-Spec驱动开发任务拆分.md`
- `docs/specs/SPEC-03-base-data-and-suppliers/spec.md`
- `docs/specs/SPEC-03-base-data-and-suppliers/tasks.md`
- `docs/delivery/SPEC-03-01/requirements.md`
- `docs/01-采购系统MVP需求文档.md` §7.2、NFR-015
- `docs/03-采购系统MVP功能设计.md` 基础数据与供应商相关章节
- `docs/05-采购系统MVP业务决策记录.md` D-007、D-008
- `docs/06-采购系统MVP技术设计基线.md` §4.4、§6、§7、§9.2、§12
- `docs/openapi/purchase-api.v1.yaml`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/README.md`
- 现有 `backend/src/caigou/platform/iam/`、迁移、测试和前端 API/权限/页面模式

## 交付物

只写 `docs/delivery/SPEC-03-01/design.md`。必须使用以下章节标题，顺序保持一致：

- `## 1. 方案概述`
- `## 2. 数据设计`
- `## 3. API 设计`
- `## 4. 权限与数据范围`
- `## 5. 事务、幂等与审计`
- `## 6. 前端设计`
- `## 7. 测试策略`
- `## 8. 迁移与回滚`
- `## 9. 风险与开放问题`

数据设计必须给出表、字段、类型、可空、默认值、唯一/CHECK/FK/索引和新增迁移 revision。API 设计必须给出方法、路径、请求、响应、错误码、分页/排序、`If-Match`/版本策略和权限要求。测试策略必须把 SPEC-03 的 AC-01～AC-09 映射到自动化测试或明确的手工证据。

## 禁止事项

- 不写产品代码、测试代码、前端组件、迁移文件或种子实现。
- 不修改 `requirements.md`、Spec、任务契约、`manifest.toml`、`approvals.toml` 或其他角色产物；bridge 会自动维护后两者，员工不得手工编辑。
- 不改变用户已确认的业务范围、优先级或开放问题结论。
- 不把附件、供应商门户、自动同步、通用幂等、成本中心/项目或下游采购业务夹带进本 Spec。
- 不虚构外部供应商字段、真实公司 IdP、生产库或公司财务汇率接口。
- 不声称未执行的验证通过；不得用占位章节代替具体设计。

## 验证

实际执行元数据中的两条命令：确认文件非空、九个必填章节齐全。另需人工自检：

- 每个 AC 都有对应测试；
- 权限编码全部符合 `<resource>:<action>`；
- 迁移只新增 revision，不修改 `0001`、`0002`；
- 所有汇率、数量和金额设计均为十进制字符串/numeric，不使用浮点。

失败时附完整摘要。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 方案摘要和关键取舍。
4. 数据/API/权限/迁移边界。
5. 实际执行的验证命令与结果。
6. AC-01～AC-09 的测试映射。
7. 与需求的偏差、未决问题和残余风险。
