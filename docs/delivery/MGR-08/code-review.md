# MGR-08 代码审查

结论：PASS

## 审查范围

- `AGENTS.md`
- `docs/development/MANAGER_PLAYBOOK.md`
- `docs/delivery/README.md`
- `docs/tasks/README.md`
- `docs/tasks/_TEMPLATE.md`
- `docs/03-采购系统MVP功能设计.md`
- `docs/tasks/MGR-08-per-delivery-governance.md`
- `docs/delivery/MGR-08/*`

## 审查要点

- 一致性：五个治理文档对“交付编号、单分支单 PR、一次合并、三个审批点、四个必需 checks”的表述一致。
- 审批约束：三个审批点未减少，仍绑定产物 SHA-256 与 commit；`release` 仍只允许 `H1 → 仅元数据 H2`。
- 委派边界：Dev/QA 可委派但不得记录审批、创建或合并 PR；经理必须独立核验。
- 安全边界：未放宽禁止路径、密钥与生产数据规则；未授予 `main` 直推权限。
- 枚举：`docs/03` 的 `RFQ` 与 `docs/openapi/purchase-api.v1.yaml` 的 `enum: [RFQ, SOLE_SOURCE]` 一致。

## 发现

- N1（低，已接受）：本次为纯文档变更，不产生代码回归；由 delivery-gate 与 `rg` 断言校验。
- N2（提示）：`docs/tasks/` 下仍有历史 `ASSIGN-*` 与 `T01-*`、`T02-*` 旧格式契约，保留历史，不回改。
- N3（提示）：未跟踪的 `docs/tasks/T03-07-test-determinism.md` 不属于本交付，未纳入提交。

## 残余风险

治理文本变更后，下一 Spec 需实际验证“一次交付一次合并”闭环；已在 `requirements.md` 风险中记录。
