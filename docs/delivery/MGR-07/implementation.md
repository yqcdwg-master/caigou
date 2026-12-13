# MGR-07 实现摘要

## 修改文件

- `AGENTS.md`：治理模式由“开发经理 + 四角色员工”改为“开发经理 + 四阶段开发”。
  - 首段：PM/TL/Dev/QA 为同一 agent 依次执行的四个阶段，不拆分为 Claude Code 员工。
  - “角色硬规则”改为“阶段硬规则”，新增“全部由 Codex 自行实现，不派发给 Claude Code 员工”。
  - 制度入口 bridge 标注为“历史工装，可选”。
  - 分支与交付规则 bridge 条目改为可选工装说明。
- `docs/tasks/MGR-07-single-agent-four-stages.md`：任务契约。
- `docs/delivery/MGR-07/*`：交付证据。

## 验证

- `rg -n '四阶段开发' AGENTS.md` 命中。
- 文档变更，无单元测试影响。

## 与方案偏差

无。
