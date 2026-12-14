# MGR-08 需求

## 背景

SPEC-04-01（PR #12）已按“一次交付、一个 Draft PR、一次 squash merge”的模式完成，
但仓库治理文本仍停留在 MGR-07 的“每任务一分支一 PR”版本，制度与实际执行不一致。
同时 `docs/03-采购系统MVP功能设计.md` 仍写 `COMPETITIVE_QUOTATION`，与 OpenAPI
枚举 `[RFQ, SOLE_SOURCE]` 不符。

## 用户故事

作为仓库维护者，我希望治理文档与实际交付方式一致：
同一 Spec 的子任务共用一个 `TASK-ID`、一个分支、一个 Draft PR 和一次审批，
在获得上线批准并满足门禁后一次合并，以便减少审批与合并开销，同时保留质量门槛。

作为文档读者，我希望采购方式名称在所有文档中与接口定义一致，避免实现歧义。

## 验收标准

- AC-01：`AGENTS.md` 明确“按 Spec 统一审批和合并，按子任务实现和验证”，同一 Spec 默认一个 Draft PR、完成全部子任务后一次 squash merge。
- AC-02：`AGENTS.md` 明确 Codex 负责经理、PM、TL；Dev、QA 可自行执行或委派，委派须限权且经理独立核验。
- AC-03：三个审批点按交付汇总，各申请一次，子任务不重复申请；审批仍绑定产物 SHA-256 与 commit。
- AC-04：`MANAGER_PLAYBOOK.md` 升为 v1.3，明确一交付一分支一 PR、子任务分次提交、TL 审查完整 diff、QA 覆盖集成回归。
- AC-05：`docs/delivery/README.md` 与 `docs/tasks/README.md`、`_TEMPLATE.md` 同步为按交付目录与主契约，移除“员工必须另建分支/PR”的旧表述。
- AC-06：`docs/03-采购系统MVP功能设计.md` 的采购方式名称改为 `RFQ`，与 OpenAPI 枚举一致。
- AC-07：三个审批点、分支保护、四个必需 checks、交付目录结构、`dry-run` 发布模式均不变。
- AC-08：不修改代码、CI、bridge 实现。

## 范围与非目标

- 范围：仅治理文档、任务/交付目录说明、采购设计文档枚举修正，以及本次交付证据。
- 非目标：不改 `backend/`、`frontend/`、`.github/`、`tools/agent_bridge/`；不新增流程设计器能力；不调整审批粒度。

## 风险

- 文档改动面较大，可能遗漏旧措辞导致前后矛盾；通过全文 `rg` 与人工核对降低风险。
- 治理文本变更不影响运行时，但会影响后续任务的执行方式；需要在下一 Spec 中验证一次交付一次合并的闭环。
