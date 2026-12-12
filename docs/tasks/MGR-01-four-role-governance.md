# MGR-01：固化四角色开发治理

你是受开发经理管理的 Claude Code 员工，角色为技术文档工程师。只修改下列允许文件，不修改业务代码，不执行 git commit、git push、merge、rebase 或其他 Git 写操作。

## 目标

把“Codex 开发经理 + PM/TL/Dev/QA 四类 Claude Code 员工”固定为可执行、可审计的仓库制度。详细流程必须放进经理手册，`AGENTS.md` 只保留简短硬规则和入口链接。

## 必读

1. `/Users/apple/code/caigou/docs/07-Spec驱动开发任务拆分.md`
2. `/Users/apple/code/caigou/docs/specs/SPEC-02-iam-and-data-scope/tasks.md`
3. `/Users/apple/code/caigou/tools/agent_bridge/README.md`
4. `/Users/apple/code/caigou/.github/workflows/backend.yml`
5. `/Users/apple/code/caigou/.github/workflows/frontend.yml`
6. 当前目录已有的 `AGENTS.md`

## 允许修改

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/tasks/README.md`
- `docs/tasks/_TEMPLATE.md`
- `docs/delivery/README.md`
- `docs/tasks/MGR-01-four-role-governance.md`（本任务包）

不得修改后端、前端、workflow、bridge 源码或其他文件。

## 必须落实的制度

1. 明确 Codex 是开发经理；PM、TL、Dev、QA 是四个独立 Claude Code 员工角色，不允许一个角色代替另一个角色做决定。
2. PM 只做需求、故事、AC、任务拆分和风险，不做技术方案、不写代码。
3. TL 只做技术方案、接口/数据设计、技术拆分、代码审查和质量门禁，不改变业务优先级。
4. Dev 只按已批准方案实现代码、单测和 Bug 修复，通过 bridge 发布 `task/<TASK-ID>` 分支和 Draft PR；不得修改需求、不得推 main、不得强推。
5. QA 只做测试用例、自动化/回归测试、测试报告、发布清单和回滚方案，不决定是否上线。
6. 用户有三个审批点：`确认需求`、`确认技术方案`、`批准上线`。经理只能在用户明确说出对应确认后才能记录审批。
7. 每个交付使用 `docs/delivery/<TASK-ID>/`，至少包含 `manifest.toml`、`requirements.md`、`design.md`、`implementation.md`、`code-review.md`、`test-report.md`、`release.md`、`approvals.toml`。
8. 严格分支保护：main 只能通过 PR 合并；必须通过 backend、frontend、agent-bridge、delivery-gate 检查；禁止强推、删除和直接推送。管理员同样受约束。
9. 每任务一个 `task/<TASK-ID>` 分支和 Draft PR，PR 使用 squash merge，一任务在 main 上形成一个提交。
10. 本轮“批准上线”只授权合并 main 和发布 dry-run，不触发真实生产部署。
11. bridge 不可用时停止分派并先修复 bridge，不允许绕过制度直接实现产品代码。
12. 经理负责创建任务契约、监控状态、审查 diff、记录审批、合并和清理；员工完成状态不等于验收通过。

## 任务模板要求

`docs/tasks/_TEMPLATE.md` 必须可被人和机器共同使用，包含一个用 HTML 注释包裹的 TOML 元数据块，字段至少包括：

- `task_id`
- `spec`
- `role`（`pm`、`tl`、`dev`、`qa`）
- `phase`
- `base_branch`
- `allowed_paths`
- `forbidden_paths`
- `depends_on`
- `allowed_tools`
- `timeout_seconds`
- `verification`

目录前缀以 `/` 结尾，其他值视为精确文件路径。正文必须包含：背景、目标、必读、交付物、禁止事项、验证、报告格式。

## 交付目录说明

`docs/delivery/README.md` 要说明 `manifest.toml`、`approvals.toml` 和各角色产物的用途、状态机、审批失效规则和 PR 引用方式，不得虚构真实部署。

## 验证

- `git diff --check`
- 用 Python 3.12 的 `tomllib` 解析 `_TEMPLATE.md` 中 TOML 示例，确认语法正确。
- 检查 `AGENTS.md` 为中文、结构清晰、说明经理制和四角色，且不重复整本手册。
- 检查所有新建 Markdown 内部相对链接目标存在。

## 报告

完成后用中文列出：修改文件、关键制度决策、实际执行的验证命令与结果、未解决问题。不要声称 commit 或 push 已完成。

## 执行记录

| 日期 | 执行者 | 结果 | 产物 |
| --- | --- | --- | --- |
| 2026-12-12 | 技术文档员工（受开发经理管理） | 制度文档已固化；未执行 commit/push | `AGENTS.md`、`docs/development/MANAGER_PLAYBOOK.md`、`docs/tasks/README.md`、`docs/tasks/_TEMPLATE.md`、`docs/delivery/README.md` |

### 验证记录

- `git diff --check`：通过（无输出）。新增文件另做尾随空白与末尾换行检查，通过。
- `tomllib` 解析 `docs/tasks/_TEMPLATE.md` 的 TOML 元数据：通过，必填字段齐全，`role=dev`、`phase=implementation`。
- `tomllib` 解析 `docs/delivery/README.md` 的 2 个 TOML 示例：通过。
- 内部相对链接检查：36 个链接全部存在（检查 6 个 Markdown 文件）。
- AGENTS.md 要点检查：中文、50 行，包含经理制、PM/TL/Dev/QA 四角色、三个审批点和制度入口。

### 未解决问题与风险

- `.github/workflows/agent-bridge.yml` 与 `delivery-gate.yml` 尚未落地；本任务禁止修改 workflow。分支保护需由仓库管理员在对应工作流存在后配置为必需检查；在此之前经理不得合并 PR。
- 分支保护、管理员约束属于 GitHub 仓库设置，无法由文档任务本身验证。
- 本任务的允许修改清单只包含 `docs/delivery/README.md`，未包含 `docs/delivery/MGR-01/`；因此执行记录写在任务包中，未为 MGR-01 创建完整交付目录。完整交付目录制度从后续任务开始执行。
- 本轮只建立制度，未执行真实生产部署；后续任务必须按本制度走审批和 dry-run。
