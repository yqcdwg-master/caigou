# 任务契约：SPEC-03-01 基础数据与供应商需求澄清

你是受开发经理管理的 PM Claude Code 员工。本阶段只产出业务需求，不设计接口、表结构、技术选型，不写产品或测试代码。

<!--
task_id = "SPEC-03-01"
title = "基础数据与供应商需求澄清"
spec = "SPEC-03-base-data-and-suppliers"
role = "pm"
phase = "requirements"
revision = 1
created_at = "2026-12-12"
updated_at = "2026-12-12"
manager = "codex"
base_branch = "main"
allowed_paths = [
  "docs/delivery/SPEC-03-01/requirements.md",
]
forbidden_paths = [
  "backend/",
  "frontend/",
  ".github/",
  "docs/tasks/",
  "docs/specs/",
  "docs/development/",
  "docs/delivery/SPEC-03-01/manifest.toml",
  "docs/delivery/SPEC-03-01/approvals.toml",
  "docs/delivery/SPEC-03-01/design.md",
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
timeout_seconds = 2400
verification = [
  "test -s docs/delivery/SPEC-03-01/requirements.md",
  "python3 -c \"from pathlib import Path; t=Path('docs/delivery/SPEC-03-01/requirements.md').read_text(encoding='utf-8'); hs=['## 背景','## 目标用户与使用场景','## 用户故事','## 验收标准','## 范围','## 非目标','## 依赖、风险与开放问题','## 业务级任务拆分与优先级']; missing=[h for h in hs if h not in t]; assert not missing, missing\"",
]
-->

## 背景

SPEC-02 已完成 IAM、`/me.allowedActions` 和全局认证接入。SPEC-03 是基础数据与供应商能力，依据：

- 上游任务 E02-03、E02-04；
- REQ-BASE-001～005、NFR-015；
- 业务决策 D-007、D-008；
- 技术基线中 `base` schema 与供应商导入约定。

本阶段只澄清用户要完成的业务动作、验收标准和范围。接口字段、数据库表、权限编码、事务实现由 TL 在用户确认需求后设计，Dev 在技术方案确认后实现。

## 目标

产出一份可由用户确认的 `requirements.md`，必须让用户能判断：

- 采购员、系统管理员、审计用户分别要完成哪些基础数据动作。
- 外部供应商名单快照与供应商门户、外部主数据的边界。
- 供应商停用/黑名单风险如何被识别和留档。
- 类别、单位、币种、手工汇率和交付地点必须满足哪些业务约束。
- 哪些场景是正常路径、异常路径和不可接受结果。
- 哪些内容明确不在本 Spec，尤其是成本中心/项目、附件、通用幂等和外部自动同步。

## 必读

- `AGENTS.md`
- `docs/07-Spec驱动开发任务拆分.md`
- `docs/specs/SPEC-03-base-data-and-suppliers/spec.md`
- `docs/specs/SPEC-03-base-data-and-suppliers/tasks.md`
- `docs/01-采购系统MVP需求文档.md` 第 7.2 节及 NFR-015
- `docs/03-采购系统MVP功能设计.md` 基础数据、供应商邀请相关章节
- `docs/05-采购系统MVP业务决策记录.md` D-007、D-008
- `docs/06-采购系统MVP技术设计基线.md` §4.4、§6、§9.2（仅理解边界，不替 TL 设计）
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/tasks/README.md`
- `docs/delivery/README.md`

## 交付物

只写 `docs/delivery/SPEC-03-01/requirements.md`，内容至少包含：

1. 背景、目标用户和使用场景。
2. 用户故事，覆盖供应商名单、供应商状态风险、类别、单位、币种、手工汇率、交付地点、权限。
3. Given/When/Then 验收标准，覆盖重复导入、整批回滚、停用/黑名单、精度、组织隔离和 403。
4. 范围内与范围外。
5. 依赖、风险、开放问题。
6. 业务级任务拆分和优先级建议。

必须把以下语义问题作为待用户确认项，不得自行决定：

- 成本中心、项目/成本归属是否属于 SPEC-03；当前 SPEC 任务拆分摘要只列供应商、类别、单位、币种、汇率和地点。
- 供应商列表是全局共享还是按组织范围；技术基线未给 `supplier.org_id`。
- 基础数据维护写接口的最终用户是否只有管理员，采购负责人是否也能维护。
- 汇率依据附件在 SPEC-04 前是否允许暂不实现；不得把附件能力塞进本 Spec。
- 供应商状态枚举的业务值，以及“停用/黑名单”对后续报价有效性的业务含义。

## 禁止事项

- 不写接口方法、路径、JSON 字段、数据库表、列、索引、迁移、权限编码或测试实现；这些属于 TL/Dev。
- 不写代码、不修改 Spec/任务契约/其他角色产物/`manifest.toml`/`approvals.toml`。
- 不扩大范围到供应商门户、账号、自动同步、外部报价导入、附件平台、通用幂等、采购申请或订单。
- 不把开放问题静默写成已决定；不假设未读取的旧行为。
- 不声称任何验证已经通过；不得用空文件或占位内容冒充完成。

## 验证

实际执行元数据中的两条命令。第一条确认文件非空，第二条确认必填章节齐全。失败时附完整摘要。

## 报告格式

用中文报告：

1. 任务号与 revision。
2. 状态：完成 / 阻塞 / 失败。
3. 交付文件及其主要结论。
4. 实际执行的验证命令与结果。
5. 需求中仍需用户确认的开放问题。
6. 与上游文档的差异、风险和建议的业务优先级。
