# MGR-07 需求

## 背景

`AGENTS.md` 把 PM、TL、Dev、QA 定义为四个独立的 Claude Code 员工角色，
并要求通过任务桥（bridge）分派。实际协作中，四阶段由 Codex 单 agent 顺序完成，
员工角色与 bridge 分派已成为冗余前置条件，增加流程成本但不增加质量。

## 用户故事

作为仓库维护者，我希望新特性开发仍保留 PM → TL → Dev → QA 四个阶段的质量门槛，
但由同一个 agent（Codex）依次执行，不再拆分独立员工、不再依赖 bridge 分派，
以便在保持审计与审批约束的同时降低交付摩擦。

## 验收标准

- AC-01：`AGENTS.md` 明确 PM、TL、Dev、QA 为同一 agent 依次执行的四个阶段，不是独立 Claude Code 员工。
- AC-02：`AGENTS.md` 明确不派发给 Claude Code 员工，并说明阶段不得跳过。
- AC-03：bridge 标注为历史工装、可选，不再作为开发前置条件。
- AC-04：审批点（确认需求、确认技术方案、批准上线）、分支保护与交付证据要求保持不变。

## 范围与非目标

- 范围：仅 `AGENTS.md` 治理文本。
- 非目标：不修改 `MANAGER_PLAYBOOK.md`、不修改 bridge 代码、不改动 CI。

## 风险

- `MANAGER_PLAYBOOK.md` 仍描述四类员工与 bridge 分派，存在文本不一致；后续单独任务同步。
