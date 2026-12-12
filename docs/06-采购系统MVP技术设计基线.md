# 采购系统 MVP 技术设计基线

| 项目 | 内容 |
| --- | --- |
| 文档版本 | v0.3 |
| 文档状态 | 后端技术栈已确认，待环境与外部集成参数确认 |
| 编写日期 | 2026-12-12 |
| 上游文档 | 需求 v0.3、模块清单 v0.3、功能设计 v0.3、开发任务拆分 v0.4 |
| 决策基线 | 《采购系统 MVP 业务决策记录》v1.0 |
| 技术基线 | ADR-001：Python/FastAPI 模块化单体 + PostgreSQL + 对象存储 + Outbox |
| 接口骨架 | [openapi/purchase-api.v1.yaml](openapi/purchase-api.v1.yaml) |

## 1. ADR-001 技术架构决策

### 1.1 背景

- 采购业务需要强事务、版本、追溯和审计，不适合把核心状态分散到多个服务。
- 审批在线下完成，系统只做模板、材料、单节点审核和状态记录。
- 供应商账号和报价在外部系统，本系统只做名单快照、邀请记录和报价文件导入。
- 关单需要校验发票入账和付款完成，财务状态需要可审计、可重试。
- 当前团队规模未定，首版应避免微服务、分布式事务和双写。

### 1.2 决策

| 领域 | 决策 |
| --- | --- |
| 架构 | 模块化单体，单一部署单元，模块通过应用服务和公开查询协作 |
| 后端 | Python 3.13 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 async + Alembic |
| 数据访问 | SQLAlchemy Declarative + asyncpg；事务、行锁和 PostgreSQL 特性保持显式 |
| 运行 | Uvicorn 应用进程 + 独立 Outbox Worker 进程，同一镜像不同启动命令 |
| 数据库 | PostgreSQL 16，使用事务、行锁、JSONB 保存不可变快照 |
| 前端 | React + TypeScript + Vite，桌面优先，Ant Design 组件体系 |
| 身份 | 优先公司 OIDC/SSO；无 SSO 时提供本地账号作为过渡 |
| 文件 | S3 兼容对象存储，数据库只保存元数据、对象键和 SHA-256 |
| 异步 | 数据库 Outbox + 单体后台 Worker，不引入消息中间件作为 MVP 前置依赖 |
| 部署 | Docker 镜像；开发用 Compose；生产支持容器平台或虚拟机部署 |
| 可观测性 | 结构化日志、请求追踪 ID、指标、健康检查、审计事件 |

### 1.3 决策理由

- 采购申请、材料、报价、授标、订单、验收和财务状态需要同一事务或明确的事件边界。
- 首版 100,000 条采购申请规模可由 PostgreSQL 和合理索引支撑，无需引入搜索集群。
- 单体并不等于单模块。领域模块、数据库 schema 和公开契约必须先划分清楚。
- Outbox 能满足通知、导出和外部同步的重试要求，同时避免“业务已成功、通知失败导致整体回滚”。
- Python/FastAPI 已由项目方确认；SQLAlchemy 明确事务和锁边界，Alembic 负责可重复迁移。

### 1.4 不采用的方案

- 微服务：跨服务事务和一致性成本高于当前业务收益。
- Java/Spring 技术栈：项目方已确认改用 Python/FastAPI，不再作为实施基线。
- 低代码流程引擎：审批已线下完成，系统不需要 BPMN。
- 供应商门户：账号和报价由外部系统负责。
- 直接在页面或报表中修改业务状态：所有状态变更必须经过应用服务。

### 1.5 业务决策技术落点

| 决策 | 技术落点 | 主要章节 |
| --- | --- | --- |
| D-001 流程终点 | 发票/付款表、财务状态汇总、关闭硬门槛和凭证校验 | 3、5.9、5.10、9.4 |
| D-002 线下审批 | 模板下载、材料事项、材料版本和采购负责人单节点审核，不建设工作流引擎 | 3、5.2、6.5、7 |
| D-003 询比价门槛 | 有效报价计算、邀请/报价缺口风险门禁，不作为硬阻断 | 5.5、5.6、12.2 |
| D-004 拆分授标 | `award_line` 按供应商拆分，按供应商生成订单并保留行级来源 | 3.3、5.7、5.8、6.5 |
| D-005 单一来源材料 | 六类理由、理由材料清单、价格依据和版本化审核 | 4.2、10.2、6.5 |
| D-006 职责分离 | 提交人/审核人校验、转交规则、无自审例外 | 7.5 |
| D-007 供应商边界 | 外部供应商快照、邀请记录、手工报价文件和版本，不建设供应商账号 | 9.2、9.3 |
| D-008 跨币种 | 原币、汇率、汇率日期、依据附件、本位币快照和比价版本锁定 | 4.1、6.6、12.2 |
| D-009 方式扩展 | 方式注册表、策略契约、页面插槽、证据和订单来源适配器 | 10 |

### 1.6 后端技术栈确认

- 2026-12-12 项目方确认后端使用 Python。
- 实施栈固定为 FastAPI + Pydantic v2 + SQLAlchemy 2.0 async + Alembic + asyncpg + PostgreSQL 16。
- 服务运行使用 Uvicorn；后台 Worker 使用独立进程复用领域服务，不引入 Java/Spring、JPA 或 Flyway。
- API 契约、状态机、事务、幂等、权限和部署边界不因语言变化而变化。
- 模块边界通过 Python 包结构、`import-linter`、Ruff、mypy/pyright 和代码评审共同约束。

## 2. 模块与部署

### 2.1 逻辑分层

```mermaid
flowchart TB
    WEB[Web/API]
    APP[应用层：用例、事务、幂等、授权]
    DOM[领域层：申请、材料、案件、寻源、授标、订单、验收、财务、关闭]
    PLT[平台层：身份、数据、文件、审计、通知、配置]

    WEB --> APP
    APP --> DOM
    APP --> PLT
    DOM --> PLT
```

### 2.2 代码模块

| 模块 | 职责 | 建议 schema |
| --- | --- | --- |
| `platform/iam` | 用户、组织、部门、角色、权限、数据范围 | `iam` |
| `platform/doc` | 附件、对象存储、哈希、访问授权 | `doc` |
| `platform/audit` | 审计事件、字段差异、时间线 | `audit` |
| `platform/config` | 编号、参数、金额精度、迁移记录 | `cfg` |
| `platform/notify` | 通知、Outbox、重试 | `ops` |
| `domain/request` | 采购申请、明细、快照 | `pr` |
| `domain/review` | 模板、金额档位、材料清单、材料版本、审核动作 | `rev` |
| `domain/case` | 采购案件、阶段、时间线、方式策略 | `case` |
| `domain/sourcing` | 询价、邀请、外部报价导入、报价版本 | `rfq` |
| `domain/decision` | 比价、评审、授标和拆分 | `dec` |
| `domain/order` | 采购订单、订单版本、来源链 | `po` |
| `domain/fulfillment` | 验收、批次、差异和整改 | `ful` |
| `domain/finance` | 发票、付款状态和凭证 | `fin` |
| `domain/close` | 关闭检查、关闭结论和归档 | `close` |
| `domain/report` | 查询模型、异步导出和统计 | `rpt` |
| `domain/extension` | 扩展字段、Hook 注册、适配器 | `ext` |

### 2.3 模块依赖规则

- 领域模块不得依赖 Web 层、第三方 SDK 或另一个模块的内部表。
- 跨模块只能通过应用服务、公开查询接口、事件或 ID 引用协作。
- 报表模块只读聚合，不反向修改业务状态。
- 财务模块只提供状态和凭证校验，不执行付款。
- 审核模块不生成审批工作流，只维护材料状态和审核动作。
- CI 必须检查模块循环依赖和跨 schema 写表。

## 3. 核心领域模型

### 3.1 聚合边界

| 聚合根 | 主要子对象 | 不变量 |
| --- | --- | --- |
| 采购申请 `PurchaseRequest` | 审批材料快照、申请明细 | 一张申请只能一种采购方式；提交后关键字段不可直接覆盖 |
| 材料审核 `MaterialReview` | 材料版本、文件、审核动作、转交 | 提交人不能自审；审核不生成审批路由 |
| 采购案件 `PurchaseCase` | 阶段实例、事件、方式快照 | 案件创建固定政策、模板和材料清单版本 |
| 询价 `Rfq` | 询价明细、受邀供应商 | 发布后需求快照不可原地修改 |
| 报价 `QuoteVersion` | 报价明细、外部文件 | 外部报价编号/文件哈希去重；版本不可覆盖 |
| 授标 `Award` | 授标明细、评审记录 | 授标数量不超申请量和报价可供量 |
| 采购订单 `PurchaseOrder` | 订单明细、版本 | 订单行必须引用授标行；累计下单量不超授标量 |
| 验收 `Acceptance` | 验收明细、差异 | 累计有效验收量不超订单量 |
| 财务状态 `OrderFinance` | 发票、付款、凭证 | 关闭前发票已入账、付款已完成 |
| 关闭记录 `CaseClosure` | 检查结果、结论 | 存在硬阻断项时不能关闭 |

### 3.2 核心关系

```mermaid
erDiagram
    PURCHASE_REQUEST ||--o{ PR_LINE : contains
    PURCHASE_REQUEST ||--o{ MATERIAL_REVIEW : has
    MATERIAL_REVIEW ||--o{ MATERIAL_VERSION : versions
    MATERIAL_VERSION ||--o{ MATERIAL_FILE : contains
    MATERIAL_REVIEW ||--o{ MATERIAL_ACTION : audited_by
    PURCHASE_REQUEST ||--o| PURCHASE_CASE : creates
    PURCHASE_CASE ||--o{ RFQ : rounds
    RFQ ||--o{ RFQ_LINE : contains
    RFQ ||--o{ RFQ_SUPPLIER : invites
    RFQ ||--o{ QUOTE_VERSION : receives
    QUOTE_VERSION ||--o{ QUOTE_LINE : contains
    PURCHASE_CASE ||--o{ SOLE_SOURCE_EVIDENCE : may_have
    PURCHASE_CASE ||--o| AWARD : awards
    AWARD ||--o{ AWARD_LINE : contains
    AWARD ||--o{ PURCHASE_ORDER : generates
    PURCHASE_ORDER ||--o{ PO_LINE : contains
    PURCHASE_ORDER ||--o{ ACCEPTANCE : receives
    ACCEPTANCE ||--o{ ACCEPTANCE_LINE : contains
    ACCEPTANCE ||--o{ DISCREPANCY : records
    PURCHASE_ORDER ||--o| ORDER_FINANCE : settles
    ORDER_FINANCE ||--o{ FIN_INVOICE : invoices
    ORDER_FINANCE ||--o{ FIN_PAYMENT : payments
    PURCHASE_CASE ||--o| CASE_CLOSURE : closes
```

### 3.3 行级追溯

```text
PR_LINE
  → RFQ_LINE
  → QUOTE_LINE (quote_version_id)
  → AWARD_LINE
  → PO_LINE
  → ACCEPTANCE_LINE
```

单一来源：

```text
PR_LINE
  → SOLE_SOURCE_PRICE_LINE
  → AWARD_LINE
  → PO_LINE
  → ACCEPTANCE_LINE
```

每条订单行必须保存 `award_line_id` 和 `source_line_id`，不得只靠标题或备注追溯。

## 4. 数据模型

### 4.1 通用约定

- 主键：UUIDv7，按时间可排序；外部引用单独保存。
- 时间：数据库统一 `timestamptz`，界面按公司时区展示。
- 金额：`numeric(20,4)`；数量：`numeric(20,6)`；汇率：`numeric(20,10)`。
- 币种：ISO 4217 三位代码。
- 乐观锁：业务表保存 `version`，更新时校验。
- 禁止物理删除；使用状态、作废、取消和归档。
- 快照使用规范化 JSONB，同时保存 SHA-256 和版本号。
- 审计事件追加写入，不允许更新或删除。

### 4.2 主要表

| schema | 表 | 关键字段 | 说明 |
| --- | --- | --- | --- |
| `pr` | `purchase_request` | id、number、org_id、dept_id、method_code、status、currency、total_amount、policy_version_id、version | 采购申请主表 |
| `pr` | `purchase_request_line` | id、request_id、line_no、category_id、quantity、unit_price、amount | 申请明细 |
| `pr` | `purchase_request_version` | id、request_id、version_no、snapshot_json、snapshot_hash | 提交快照 |
| `rev` | `review_policy` | id、version_no、effective_from、status | 金额档位和材料政策 |
| `rev` | `review_policy_tier` | id、policy_id、min_amount、max_amount、required_levels_json | 四档金额政策 |
| `rev` | `review_template` | id、stage_code、method_code、name、object_key、version_no | 模板文件 |
| `rev` | `review_checklist` | id、policy_id、stage_code、method_code、reason_type | 材料清单 |
| `rev` | `material_review` | id、subject_type、subject_id、stage_code、status、current_version、reviewer_id、version | 材料审核主表 |
| `rev` | `material_version` | id、material_review_id、version_no、submitted_by、submitted_at、status | 材料版本 |
| `rev` | `material_file` | id、material_version_id、attachment_id、file_role | 材料文件 |
| `rev` | `material_action` | id、material_review_id、material_version_id、action、actor_id、comment、created_at | 通过/退回/转交 |
| `case` | `purchase_case` | id、number、request_id、method_code、strategy_version、status、current_stage、currency、awarded_amount | 采购案件 |
| `case` | `case_stage` | id、case_id、stage_code、status、entered_at、completed_at | 阶段实例 |
| `case` | `case_event` | id、case_id、event_type、payload_json、actor_id、created_at | 案件时间线 |
| `rfq` | `rfq` | id、case_id、round_no、status、currency、tax_mode、deadline_at、snapshot_version | 询价轮次 |
| `rfq` | `rfq_line` | id、rfq_id、request_line_id、quantity、spec_text | 询价快照 |
| `rfq` | `rfq_supplier` | id、rfq_id、supplier_id、invite_status、response_status、sent_at | 邀请记录 |
| `rfq` | `quote_version` | id、rfq_id、supplier_id、external_quote_no、version_no、status、currency、rate、rate_date、base_amount | 外部报价版本 |
| `rfq` | `quote_line` | id、quote_version_id、rfq_line_id、quantity、unit_price、tax_rate、compliance | 报价明细 |
| `rfq` | `quote_file` | id、quote_version_id、attachment_id、sha256 | 原始报价文件 |
| `dec` | `evaluation` | id、case_id、reviewer_id、scope_json、conclusion、risk | 评审记录 |
| `dec` | `award` | id、case_id、status、currency、total_amount、version | 授标决定 |
| `dec` | `award_line` | id、award_id、request_line_id、quote_line_id、supplier_id、quantity、unit_price | 授标拆分 |
| `dec` | `sole_source_evidence` | id、case_id、reason_type、supplier_id、price_rationale_json、version | 单一来源论证 |
| `po` | `purchase_order` | id、number、case_id、supplier_id、status、currency、total_amount、version | 采购订单 |
| `po` | `purchase_order_line` | id、order_id、award_line_id、source_line_id、quantity、unit_price | 订单行 |
| `po` | `purchase_order_version` | id、order_id、version_no、snapshot_json、snapshot_hash | 发布版本 |
| `ful` | `acceptance` | id、number、order_id、status、accepted_by、accepted_at | 验收记录 |
| `ful` | `acceptance_line` | id、acceptance_id、order_line_id、accepted_qty、rejected_qty | 验收明细 |
| `ful` | `discrepancy` | id、acceptance_id、acceptance_line_id、type、status、resolution | 差异 |
| `fin` | `order_finance` | id、order_id、invoice_status、payment_status、version | 订单财务摘要 |
| `fin` | `finance_invoice` | id、order_id、status、amount、external_ref、voucher_id、posted_at | 发票状态 |
| `fin` | `finance_payment` | id、order_id、status、amount、external_ref、voucher_id、paid_at | 付款状态 |
| `fin` | `finance_action` | id、order_id、action、actor_id、before_json、after_json | 财务变更审计 |
| `close` | `case_closure` | id、case_id、result、conclusion、delivery_performance、quality_performance、closed_by | 关闭记录 |
| `close` | `close_check_snapshot` | id、case_id、check_result_json、snapshot_hash | 关闭检查快照 |

### 4.3 索引基线

- `purchase_request(number)` 唯一索引。
- `purchase_request(org_id, dept_id, status, updated_at desc)`。
- `material_review(status, reviewer_id, submitted_at)`。
- `quote_version(rfq_id, supplier_id, version_no)` 唯一。
- `quote_version(rfq_id, external_quote_no, version_no)` 唯一，既防止重复导入，也允许同一外部报价形成修订版本。
- 每个 `(rfq_id, supplier_id)` 最多一条 `is_current = true` 的报价版本，使用部分唯一索引约束。
- `purchase_order(case_id, supplier_id, status)`。
- `finance_invoice(order_id, status)`、`finance_payment(order_id, status)`。
- `audit_event(aggregate_type, aggregate_id, occurred_at desc)`。
- 大列表查询必须走组合索引，禁止全表扫描。

### 4.4 平台与追溯补充表

以下表是业务表能够安全运行的最低平台基线，与业务 schema 分开管理。

| schema | 表 | 关键字段 | 说明 |
| --- | --- | --- | --- |
| `iam` | `app_user` | id、subject、display_name、email、status | 用户身份，本地账号仅为过渡方案 |
| `iam` | `organization` | id、code、name、status | 公司或法人主体 |
| `iam` | `department` | id、org_id、parent_id、code、name | 部门树 |
| `iam` | `role` | id、code、name、role_type | 角色定义 |
| `iam` | `permission` | code、resource、action | 稳定动作权限 |
| `iam` | `user_role` | user_id、role_id、org_id、dept_id | 一个用户可有多个范围角色 |
| `iam` | `role_permission` | role_id、permission_code | 角色动作授权 |
| `iam` | `data_scope` | id、role_id、scope_type、scope_ref | `SELF/DEPT/ORG/CATEGORY/ASSIGNED/ALL_AUDIT` |
| `base` | `supplier` | id、external_id、code、name、status、synced_at、version | 外部供应商名单快照 |
| `base` | `supplier_contact` | id、supplier_id、name、email、phone、is_primary | 业务联系人，不含门户账号 |
| `base` | `category` | id、org_id、code、name、goods_or_service、status | 采购类别 |
| `base` | `uom` | code、name、precision | 计量单位 |
| `base` | `currency` | code、name、minor_unit、status | ISO 4217 币种 |
| `base` | `fx_rate_reference` | id、base_currency、quote_currency、rate、rate_date、source、attachment_id | 手工汇率依据 |
| `base` | `delivery_location` | id、org_id、code、name、address、status | 交付地点 |
| `doc` | `attachment` | id、org_id、object_key、file_name、content_type、size_bytes、sha256、scan_status、upload_status、created_by | 文件元数据 |
| `doc` | `attachment_link` | id、attachment_id、subject_type、subject_id、file_role、immutable | 文件与业务对象多对多关系 |
| `doc` | `file_scan` | id、attachment_id、engine、result、signature、scanned_at | 病毒扫描结果 |
| `audit` | `audit_event` | id、trace_id、actor_id、action、aggregate_type、aggregate_id、before_json、after_json、reason、ip、occurred_at | 追加写审计 |
| `ops` | `outbox_event` | id、aggregate_type、aggregate_id、event_type、payload_json、status、attempts、next_attempt_at、last_error、created_at、published_at | 事务内事件 |
| `ops` | `idempotency_key` | actor_id、operation、idempotency_key、request_hash、response_status、response_json、expires_at | 关键命令幂等 |
| `ops` | `notification` | id、event_id、template_code、recipient、channel、status、attempts、sent_at、last_error | 站内和邮件发送记录 |
| `ops` | `export_job` | id、actor_id、export_type、filter_json、status、object_key、record_count、created_at、completed_at | 异步导出 |
| `ext` | `field_definition` | id、entity_code、field_code、data_type、required、visible、version | 扩展字段定义 |
| `ext` | `form_layout` | id、entity_code、layout_code、version、config_json、status | 表单和列表布局 |
| `ext` | `entity_extension_value` | id、entity_type、entity_id、field_code、value_text、value_number、value_date、value_json、version | 简单扩展字段值 |
| `ext` | `method_registry` | code、name、strategy_version、status、capabilities_json | 采购方式注册表 |
| `ext` | `hook_registration` | id、extension_code、hook_type、order_no、failure_policy、version、status | Hook 注册 |
| `ext` | `hook_execution` | id、hook_id、subject_type、subject_id、idempotency_key、status、duration_ms、error_json | Hook 执行记录 |
| `ext` | `migration_record` | id、module_code、from_version、to_version、status、applied_at、details_json | 扩展迁移记录 |
| `fin` | `finance_inbox_event` | id、external_event_id、event_type、payload_hash、signature_valid、process_status、order_id、error_json、received_at、processed_at | 财务同步事件去重与处理 |

### 4.5 关键约束

- `material_review` 唯一键为 `(subject_type, subject_id, subject_version, stage_code, review_type)`；业务对象新版本产生新审核记录，旧记录只读。
- `case_stage` 唯一键为 `(case_id, stage_code, occurrence_no)`；重新寻源不能被实现为覆盖原阶段。
- `award_line` 必须且只能引用 `quote_line_id` 或 `sole_source_price_line_id` 之一，使用 `source_type` 和数据库 `CHECK` 约束。
- `purchase_order_line` 必须引用 `award_line_id`，同时保存冗余的 `source_line_id`；发布时服务端重新校验两者一致。
- `finance_invoice` 和 `finance_payment` 必须保存 `source_type=MANUAL|EXTERNAL_SYNC`、外部事件 ID、外部引用、原币金额、本位币金额和凭证附件。
- 所有业务表保存 `created_at`、`updated_at`、`created_by`、`updated_by`、`version`；状态变更另写审计和案件事件。
- 数据库枚举使用 `varchar + CHECK`，避免 PostgreSQL 原生枚举难以安全演进；值对象在应用层集中定义。

## 5. 状态机与迁移控制

### 5.1 统一规则

- 状态只能由应用服务命令迁移，页面、报表、批处理和外部接口不得直接更新状态列。
- 一个命令在一个数据库事务内完成：授权、前置状态、业务校验、状态写入、审计、案件事件、Outbox。
- 每个聚合使用 `version` 乐观锁；客户端修改时必须携带 `If-Match`。累计数量类操作额外锁定父聚合行。
- 状态迁移全部显式注册，未知迁移返回 `STATE_CONFLICT`，不采用“当前状态任意修改”的通用更新。
- 材料审核、验收、发票和付款使用独立状态维度，禁止塞入案件单一状态。
- `APPROVED` 不是业务前行许可证。除关闭硬门槛外，材料退回、材料未上传和材料审核未通过均不阻断。
- 硬阻断只来自系统完整性约束：来源链断裂、数量超限、发票未入账、付款未完成、财务凭证缺失、未处理差异和未完成订单。

### 5.2 材料审核状态

```mermaid
stateDiagram-v2
    [*] --> NOT_REQUIRED: 阶段无需材料
    [*] --> PENDING_UPLOAD: 创建材料事项
    PENDING_UPLOAD --> DRAFT: 保存未完成材料
    DRAFT --> PENDING_REVIEW: 提交完整材料
    PENDING_UPLOAD --> PENDING_REVIEW: 直接提交完整材料
    PENDING_REVIEW --> APPROVED: 通过
    PENDING_REVIEW --> RETURNED: 退回补件
    RETURNED --> DRAFT: 新建补件版本
    RETURNED --> PENDING_REVIEW: 新建并提交补件版本
    APPROVED --> PENDING_REVIEW: 业务对象新版本重新审核
```

| 状态 | 含义 | 可执行动作 |
| --- | --- | --- |
| `NOT_REQUIRED` | 当前阶段无材料要求 | 无 |
| `PENDING_UPLOAD` | 需要材料但尚无材料版本 | 保存草稿、上传文件、提交 |
| `DRAFT` | 有未提交的材料版本 | 编辑草稿、上传文件、提交 |
| `PENDING_REVIEW` | 材料版本已提交，等待采购负责人 | 通过、退回、转交 |
| `APPROVED` | 当前材料版本通过 | 查看历史；业务对象新版本时重开 |
| `RETURNED` | 当前材料版本被退回 | 新建补件版本 |

约束：

- 材料提交人不得等于当前审核人，也不得通过转交绕回自己。
- 通过和退回必须绑定具体 `material_version_id`；并发审核时只有一个动作成功，另一方返回 `VERSION_CONFLICT`。
- 退回必须填写意见；通过可填写意见。
- 转交只改变 `reviewer_id`，不改变材料状态；必须记录原因、原审核人、新审核人和材料版本。
- `APPROVED` 仅表示材料审核事实；授标、订单、验收和关闭是否继续由各自命令决定。

### 5.3 采购申请

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: 提交
    SUBMITTED --> DRAFT: 撤回且尚未创建案件
    SUBMITTED --> IN_PROGRESS: 幂等创建案件
    IN_PROGRESS --> COMPLETED: 关联案件关闭
    DRAFT --> CANCELLED: 作废
    SUBMITTED --> CANCELLED: 取消
    IN_PROGRESS --> CANCELLED: 终止采购
    COMPLETED --> [*]
    CANCELLED --> [*]
```

| 命令 | 前置状态 | 后置状态 | 关键约束 |
| --- | --- | --- | --- |
| `submit` | `DRAFT` | `SUBMITTED` | 必填、明细、金额、方式专属规则通过；提交快照生成 |
| `withdraw` | `SUBMITTED` | `DRAFT` | 尚未创建案件；原提交快照保留 |
| `cancel` | `DRAFT/SUBMITTED/IN_PROGRESS` | `CANCELLED` | 填写原因；存在已发布订单时禁止直接取消 |
| `complete` | `IN_PROGRESS` | `COMPLETED` | 只由案件关闭命令调用，不接受页面直接触发 |

`SUBMITTED` 状态下允许材料继续补齐、退回和重传，不改变申请业务状态。材料审核状态变化不得阻止案件创建。

### 5.4 采购案件与阶段

案件生命周期：

```mermaid
stateDiagram-v2
    [*] --> PREPARING
    PREPARING --> SOURCING: 初始化方式寻源
    SOURCING --> QUOTING: 询价已发布
    SOURCING --> EVALUATING: 单一来源论证进入评审
    QUOTING --> EVALUATING: 询价关闭或截止
    QUOTING --> FAILED: 终止且无有效结论
    EVALUATING --> PENDING_AWARD_MATERIALS: 授标提交
    EVALUATING --> FAILED: 评审失败
    PENDING_AWARD_MATERIALS --> AWARDED: 授标锁定
    PENDING_AWARD_MATERIALS --> EVALUATING: 授标退回调整
    AWARDED --> ORDERING: 开始生成订单
    ORDERING --> FULFILLING: 至少一张订单发布
    FULFILLING --> PENDING_CLOSE: 全部订单完成或取消
    PENDING_CLOSE --> CLOSED: 硬门槛通过并关闭
    PENDING_CLOSE --> FULFILLING: 新增或重开订单
    FAILED --> SOURCING: 新一轮寻源
    PREPARING --> CANCELLED: 终止
    SOURCING --> CANCELLED: 终止
    QUOTING --> CANCELLED: 终止
    EVALUATING --> CANCELLED: 终止
    PENDING_AWARD_MATERIALS --> CANCELLED: 终止
    AWARDED --> CANCELLED: 终止
    ORDERING --> CANCELLED: 终止
    FAILED --> CANCELLED: 终止
    CLOSED --> [*]
    CANCELLED --> [*]
```

案件阶段使用独立记录，建议状态：

| 阶段状态 | 含义 |
| --- | --- |
| `NOT_STARTED` | 尚未进入 |
| `IN_PROGRESS` | 正在办理 |
| `COMPLETED` | 本阶段事实已完成 |
| `COMPLETED_WITH_RISK` | 已完成，但材料或数量门槛未审核通过 |
| `SKIPPED` | 当前方式不适用 |
| `CANCELLED` | 阶段终止 |

阶段门禁结果单独保存为 `gate_result`：

| 门禁结果 | 含义 | 是否阻断 |
| --- | --- | --- |
| `PASS` | 全部检查通过 | 否 |
| `RISK` | 材料、邀请数、有效报价数或供应商状态存在风险 | 否，持续展示 |
| `BLOCKED` | 来源、数量、状态或财务完整性校验失败 | 是 |

规则：

- `COMPLETED_WITH_RISK` 不阻止生成授标、订单、验收或关闭。
- 关闭阶段的 `gate_result=BLOCKED` 是唯一允许阻断案件关闭的通用阶段门禁。
- 材料审核结果不直接决定案件生命周期；页面同时展示案件状态和材料状态。
- 案件终点是 `CLOSED`，不是“验收完成”。验收完成只能进入 `PENDING_CLOSE`。

### 5.5 询价

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> ISSUED: 发布
    ISSUED --> CLOSED: 截止或提前关闭
    CLOSED --> EVALUATING: 开始评审
    EVALUATING --> COMPLETED: 形成询价结论
    EVALUATING --> FAILED: 无可用结论
    DRAFT --> CANCELLED: 取消
    ISSUED --> CANCELLED: 取消
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

- `ISSUED` 后询价明细、邀请范围和截止时间不可原地修改；增补供应商或需求变更需记录原因或新轮次。
- 截止时间由数据库时间判定；调度器延迟不能把逾期报价变成有效报价。
- 邀请数不足 3 家、有效报价不足 1 家只写 `RISK`，不阻止 `CLOSED`、`EVALUATING` 或后续授标。
- 一轮失败后创建新 `rfq`，`round_no` 递增，旧轮次、报价和文件只读。

### 5.6 报价版本

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: 确认导入
    SUBMITTED --> SUPERSEDED: 新版本替代
    DRAFT --> WITHDRAWN: 撤回
    SUBMITTED --> WITHDRAWN: 截止前且未被引用
    SUBMITTED --> INVALID: 作废
    SUBMITTED --> SELECTED: 中选
    SUBMITTED --> NOT_SELECTED: 未中选
    SUPERSEDED --> [*]
    WITHDRAWN --> [*]
    INVALID --> [*]
    SELECTED --> [*]
    NOT_SELECTED --> [*]
```

- 首次导入成功即形成 `SUBMITTED`；导入草稿尚未确认时为 `DRAFT`。
- 同一外部报价编号重新导入时创建新 `version_no`，旧版本原子迁移为 `SUPERSEDED`。
- 已 `SELECTED` 或已被授标引用的报价不能撤回、作废或删除。
- `INVALID` 需要有权限、原因和证据；`INVALID` 报价不进入有效报价统计和正常授标候选。
- 逾期、部分符合或供应商停用的报价可以 `SUBMITTED`，但 `effective=false`，并保留具体原因。

### 5.7 授标决定

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: 提交
    SUBMITTED --> LOCKED: 锁定
    SUBMITTED --> DRAFT: 退回调整
    LOCKED --> SUPERSEDED: 创建调整版本并锁定
    DRAFT --> CANCELLED: 取消
    SUBMITTED --> CANCELLED: 取消
    LOCKED --> CANCELLED: 未生成订单前终止
    SUPERSEDED --> [*]
    CANCELLED --> [*]
```

- 锁定授标只校验来源、数量、金额和审批政策快照，不要求材料已通过。
- 锁定后不得直接改供应商、数量、单价或来源；任何调整创建新版本。
- 材料审核状态按授标版本独立保存；历史版本的审核意见不复制到新版本。
- 已生成订单的授标版本不得取消；只能取消或调整未下单行，并保留来源关系。

### 5.8 订单与验收

订单状态：

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> ISSUED: 发布
    ISSUED --> CLOSED: 履约完成且财务关闭
    DRAFT --> CANCELLED: 取消
    ISSUED --> CANCELLED: 终止，且无有效验收
    CLOSED --> [*]
    CANCELLED --> [*]
```

派生状态：

| 维度 | 取值 | 计算规则 |
| --- | --- | --- |
| 验收状态 | `NOT_STARTED/PARTIAL/COMPLETED/EXCEPTION` | 由有效验收明细和未处理差异计算 |
| 材料审核状态 | `NOT_REQUIRED/DRAFT/PENDING_UPLOAD/PENDING_REVIEW/APPROVED/RETURNED` | 读取订单适用材料事项，不在订单表维护重复状态源 |
| 发票状态 | `NOT_RECORDED/PENDING/POSTED/VOIDED` | 读取有效发票记录汇总 |
| 付款状态 | `NOT_RECORDED/PENDING/PAID/FAILED/REFUNDED` | 读取有效付款记录汇总 |

验收状态：

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: 提交
    SUBMITTED --> EXCEPTION_PENDING: 存在未处理差异
    EXCEPTION_PENDING --> SUBMITTED: 差异闭环
    DRAFT --> VOIDED: 作废
    SUBMITTED --> VOIDED: 受控作废
    VOIDED --> [*]
```

- 提交验收时锁定订单行和已验收数量，防止并发超收。
- 验收作废必须恢复可验收数量，写原因、审计并重算订单验收状态。
- 差异未关闭时订单不能 `CLOSED`，也不能作为案件关闭的完成订单。
- 订单行全部验收完成，且未交付余量通过差异处理 `CLOSE` 明确短交关闭后，视为履约完成。
- 履约完成、发票已入账、付款已完成且凭证完整时，订单由系统自动置为 `CLOSED`；页面不直接编辑订单终态。

### 5.9 发票与付款

发票状态：

| 当前 | 允许迁移 | 说明 |
| --- | --- | --- |
| `NOT_RECORDED` | `PENDING` | 开始登记 |
| `PENDING` | `POSTED`、`VOIDED` | 入账必须提供凭证和入账时间 |
| `POSTED` | `VOIDED` | 红冲或作废必须提供原因和凭证，且阻止已关闭案件 |
| `VOIDED` | `PENDING` | 重新登记有效发票 |

付款状态：

| 当前 | 允许迁移 | 说明 |
| --- | --- | --- |
| `NOT_RECORDED` | `PENDING` | 开始登记 |
| `PENDING` | `PAID`、`FAILED` | 完成付款必须提供付款凭证和付款时间 |
| `FAILED` | `PENDING` | 重新发起或重新登记 |
| `PAID` | `REFUNDED` | 退款必须提供凭证；已关闭案件需走受控变更 |
| `REFUNDED` | `PENDING` | 重新付款登记 |

规则：

- 关闭前，订单有效发票合计必须覆盖订单含税金额并至少有一条 `POSTED`；付款合计必须覆盖应付款并至少有一条 `PAID`。
- 允许分次发票和分次付款，不使用单一状态代表全部金额。
- 手工登记和外部同步必须保存 `source_type`；同一外部事件重复推送不得生成重复记录。
- 发票 `POSTED` 和付款 `PAID` 后，金额、外部引用和凭证不得原地修改；修正通过作废后重登或外部冲正事件完成。

### 5.10 案件关闭

关闭检查结果分为：

| 分类 | 检查项 | 结果 |
| --- | --- | --- |
| 硬阻断 | 发票未入账、付款未完成、财务凭证缺失 | `BLOCKED` |
| 硬阻断 | 存在未完成订单、未处理验收差异、来源链断裂 | `BLOCKED` |
| 风险 | 材料未上传、待审核、退回或未通过 | `RISK` |
| 风险 | 邀请数不足、有效报价不足、非最低价未说明 | `RISK` |
| 通过 | 全部硬阻断项满足 | `PASS` |

关闭命令必须：

1. 在事务内锁定案件及关联订单财务记录。
2. 重新计算关闭检查，不使用页面缓存的检查结果。
3. 校验 `gate_result` 不存在 `BLOCKED`。
4. 保存关闭结论、检查快照哈希、材料风险摘要和关闭附件。
5. 将案件置为 `CLOSED`、申请置为 `COMPLETED`，并写入审计、案件事件和 Outbox。

关闭后，所有业务写命令统一返回 `CASE_CLOSED`，仅允许受控的查看、导出和依法留痕的更正流程。

### 5.11 命令迁移总表

| 领域 | 命令 | 幂等 | 并发控制 | 事务内副作用 |
| --- | --- | --- | --- | --- |
| 申请 | 提交、撤回、取消 | 是 | `If-Match` | 快照、审计、事件 |
| 材料 | 提交、通过、退回、转交 | 是 | 材料和版本双重校验 | 审核动作、通知 Outbox |
| 案件 | 创建、阶段迁移、关闭 | 是 | 案件行锁/版本 | 阶段、时间线、审计 |
| 询价 | 发布、关闭、取消、新轮次 | 是 | 询价版本 | 快照、邀请、事件 |
| 报价 | 导入、修订、作废 | 是 | 外部编号/哈希唯一键 | 版本替代、文件绑定、审计 |
| 授标 | 提交、锁定、调整 | 是 | 授标版本 + 父行锁 | 来源校验、锁定快照 |
| 订单 | 生成、发布、取消 | 是 | 授标行累计锁 | 订单版本、来源链、事件 |
| 验收 | 提交、作废、差异闭环 | 是 | 订单行锁 | 数量重算、状态回写 |
| 财务 | 登记、入账、付款、冲正 | 是 | 订单财务行锁 | 财务动作、凭证、审计 |
| 关闭 | 关闭案件 | 是 | 案件行锁 | 检查快照、只读归档、事件 |

## 6. API 契约

### 6.1 通用协议

| 项目 | 约定 |
| --- | --- |
| 基础路径 | `/api/v1` |
| 传输 | HTTPS，`application/json; charset=utf-8` |
| 身份 | `Authorization: Bearer <OIDC access token>`；本地账号过渡期使用同形态令牌 |
| 命名 | JSON 字段使用 `camelCase`；枚举使用大写常量 |
| ID | UUID 字符串；业务编号单独字段，不能替代 ID |
| 时间 | ISO 8601 带偏移，例如 `2026-12-12T10:30:00+08:00`；数据库存 UTC |
| 金额 | JSON 字符串十进制，例如 `"12345.6700"`；禁止使用浮点数 |
| 数量 | JSON 字符串十进制，保留 6 位小数 |
| 币种 | ISO 4217，例如 `CNY`、`USD` |
| 操作语义 | 查询用 `GET`，创建用 `POST`，整体编辑用 `PUT`，状态动作用 `/actions/{action}` |
| 响应 | 单资源返回资源对象；列表返回 `data + page`；无内容返回 `204` |
| 追踪 | 所有响应返回 `X-Trace-Id`，与日志和审计一致 |

金额、汇率和数量在 TypeScript 端使用字符串或专用 decimal 库，不能直接转为 IEEE 754 浮点数参与计算。

### 6.2 幂等与并发

关键命令必须携带：

```http
Idempotency-Key: 0f47ac10-8e5c-4d4e-b7f7-7b3d7f1f8a11
```

规则：

- 幂等范围为 `actor_id + HTTP method + normalized path + Idempotency-Key`。
- 首次请求保存请求体 SHA-256、处理状态和响应快照，默认保留 24 小时。
- 同键同请求重试返回首次响应和原 HTTP 状态，不重复产生业务记录。
- 同键不同请求体返回 `409 IDEMPOTENCY_KEY_REUSED`。
- 处理中重复请求返回 `409 REQUEST_IN_PROGRESS`，客户端稍后重试。
- 幂等记录通过唯一索引并发安全；不能只在应用内存中实现。

修改类请求携带：

```http
If-Match: "17"
```

版本不匹配返回 `409 VERSION_CONFLICT`，响应包含 `currentVersion` 和最新资源摘要。服务端不接受“强制覆盖”参数。

累计数量竞争使用父聚合 `SELECT ... FOR UPDATE`，并配合数据库唯一约束和 `CHECK` 约束；乐观锁不能单独保证累计量不超限。

### 6.3 分页、筛选与排序

- 标准列表使用 `page`（从 0 开始）和 `size`（默认 20，最大 100），返回 `page.totalElements`。
- 时间线和审计列表使用 `cursor`，避免深分页；返回 `page.nextCursor`。
- 排序使用 `sort=updatedAt,desc`；只允许白名单字段。
- 筛选参数必须显式，不接收任意 JSON 查询表达式。
- 列表只返回摘要字段；详情和大文本单独读取。
- 导出不直接流式扫描业务主表，使用异步导出任务和只读查询模型。

### 6.4 错误契约

错误使用 `application/problem+json`：

```json
{
  "type": "https://purchase.example/problems/state-conflict",
  "title": "业务状态不允许该操作",
  "status": 409,
  "code": "STATE_CONFLICT",
  "detail": "材料版本已进入 APPROVED，不能再次退回。",
  "instance": "/api/v1/material-reviews/7e9d.../actions/return",
  "traceId": "b8a5...",
  "fieldErrors": [],
  "details": {
    "currentState": "APPROVED",
    "allowedStates": []
  }
}
```

错误码基线：

| HTTP | code | 场景 |
| --- | --- | --- |
| 400 | `MALFORMED_REQUEST` | JSON、日期、金额格式错误 |
| 401 | `UNAUTHENTICATED` | 无有效身份令牌 |
| 403 | `ACCESS_DENIED` | 无动作权限 |
| 403 | `DATA_SCOPE_DENIED` | 超出组织、部门或分配范围 |
| 403 | `SOD_VIOLATION` | 自审或职责分离冲突 |
| 404 | `RESOURCE_NOT_FOUND` | 对象不存在或无权感知 |
| 409 | `STATE_CONFLICT` | 前置状态不允许 |
| 409 | `VERSION_CONFLICT` | 乐观锁失败 |
| 409 | `IDEMPOTENCY_KEY_REUSED` | 同键不同请求 |
| 409 | `REQUEST_IN_PROGRESS` | 同键请求仍在处理 |
| 409 | `DUPLICATE_QUOTE` | 外部编号或文件哈希重复 |
| 409 | `QUANTITY_EXCEEDED` | 授标、下单或验收累计超量 |
| 409 | `SOURCE_CHAIN_INVALID` | 来源行缺失、失效或跨对象不一致 |
| 409 | `FILE_NOT_READY` | 文件未上传完成或未通过病毒扫描 |
| 409 | `CLOSE_BLOCKED` | 存在硬阻断项 |
| 409 | `CHECK_SNAPSHOT_STALE` | 关闭检查快照已过期，需刷新确认 |
| 409 | `CASE_CLOSED` | 案件关闭后尝试修改 |
| 422 | `VALIDATION_FAILED` | 字段或业务规则校验失败 |
| 422 | `UNKNOWN_ORDER_REFERENCE` | 外部财务事件无法匹配订单 |
| 428 | `PRECONDITION_REQUIRED` | 修改请求缺少 `If-Match` |
| 429 | `RATE_LIMITED` | 请求过于频繁 |
| 500 | `INTERNAL_ERROR` | 未预期错误，不泄露内部细节 |

`CLOSE_BLOCKED.details.blockers[]` 至少包含 `code`、`title`、`subjectType`、`subjectId`、`resolutionPath`，页面必须能直接提供处理入口。

### 6.5 接口清单

以下为 MVP 应用服务入口。完整字段和示例见 OpenAPI 骨架。

#### 身份与基础数据

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/me` | 当前用户、角色、组织、部门和动作权限 |
| `GET` | `/suppliers` | 供应商名单查询 |
| `POST` | `/suppliers/import` | 导入外部供应商名单快照 |
| `GET` | `/base-data/{type}` | 类别、单位、币种、交付地点等只读查询 |

#### 采购申请

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/purchase-requests` | 按状态、组织、部门、方式、日期查询 |
| `POST` | `/purchase-requests` | 创建草稿 |
| `GET` | `/purchase-requests/{id}` | 详情、状态、允许动作和材料摘要 |
| `PUT` | `/purchase-requests/{id}` | 更新草稿，要求 `If-Match` |
| `POST` | `/purchase-requests/{id}/actions/submit` | 提交并生成快照 |
| `POST` | `/purchase-requests/{id}/actions/withdraw` | 撤回未建案件申请 |
| `POST` | `/purchase-requests/{id}/actions/cancel` | 作废或取消 |

#### 材料审核

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/material-reviews` | 待审核、已退回、已通过和我的材料 |
| `GET` | `/material-reviews/{id}` | 材料上下文、版本、文件和审核历史 |
| `POST` | `/material-reviews/{id}/versions` | 新建材料版本并绑定附件 |
| `POST` | `/material-reviews/{id}/actions/submit` | 提交具体材料版本 |
| `POST` | `/material-reviews/{id}/actions/approve` | 通过，要求 `If-Match` 和 `versionId` |
| `POST` | `/material-reviews/{id}/actions/return` | 退回补件，必须填写意见 |
| `POST` | `/material-reviews/{id}/actions/transfer` | 转交另一名采购负责人 |

#### 附件

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/attachments/upload-intents` | 创建上传意图和短期签名 URL |
| `POST` | `/attachments/{id}/complete` | 确认上传完成，触发哈希校验和病毒扫描 |
| `GET` | `/attachments/{id}` | 文件元数据、扫描状态和关联对象 |
| `POST` | `/attachments/{id}/download-url` | 每次授权后签发短期下载 URL |

#### 采购案件与方式

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/cases` | 案件列表 |
| `GET` | `/cases/{id}` | 案件总览、阶段、材料、订单、验收和财务摘要 |
| `GET` | `/cases/{id}/timeline` | 案件时间线，支持游标分页 |
| `GET` | `/cases/{id}/capabilities` | 当前方式版本返回页面插槽和允许动作 |
| `GET` | `/cases/{id}/comparison` | 询比价同口径比较 |
| `GET` | `/cases/{id}/sole-source` | 单一来源论证 |
| `PUT` | `/cases/{id}/sole-source` | 保存论证草稿 |
| `POST` | `/cases/{id}/evaluations` | 新增评审记录 |
| `POST` | `/cases/{id}/awards` | 创建授标草稿 |

#### 询价与报价

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/cases/{caseId}/rfqs` | 询价轮次 |
| `POST` | `/cases/{caseId}/rfqs` | 创建询价草稿 |
| `GET` | `/rfqs/{id}` | 询价详情 |
| `PUT` | `/rfqs/{id}` | 更新草稿 |
| `POST` | `/rfqs/{id}/suppliers` | 增加受邀供应商 |
| `DELETE` | `/rfqs/{id}/suppliers/{supplierId}` | 发布前移除邀请，不物理删除记录 |
| `POST` | `/rfqs/{id}/actions/publish` | 发布询价 |
| `POST` | `/rfqs/{id}/actions/close` | 截止或提前关闭 |
| `POST` | `/rfqs/{id}/actions/cancel` | 取消 |
| `GET` | `/rfqs/{id}/quotes` | 报价版本列表 |
| `POST` | `/quotes/import` | 导入外部报价，创建首版 |
| `POST` | `/quotes/{id}/versions` | 导入外部报价修订 |
| `POST` | `/quotes/{id}/actions/withdraw` | 撤回未被引用报价 |
| `POST` | `/quotes/{id}/actions/invalidate` | 作废报价 |

#### 授标与订单

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/awards/{id}` | 授标详情和来源 |
| `PUT` | `/awards/{id}` | 更新草稿 |
| `POST` | `/awards/{id}/actions/submit` | 提交授标 |
| `POST` | `/awards/{id}/actions/lock` | 锁定授标 |
| `POST` | `/awards/{id}/versions` | 创建调整版本 |
| `POST` | `/awards/{id}/order-generation` | 按供应商生成订单草稿 |
| `GET` | `/orders` | 订单列表 |
| `GET` | `/orders/{id}` | 订单详情、多状态摘要和来源链 |
| `PUT` | `/orders/{id}` | 编辑订单草稿 |
| `POST` | `/orders/{id}/actions/issue` | 发布订单 |
| `POST` | `/orders/{id}/actions/cancel` | 取消订单 |
| `GET` | `/orders/{id}/pdf` | 生成与当前发布版本一致的 PDF |

#### 验收、财务与关闭

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/orders/{id}/acceptances` | 验收记录 |
| `POST` | `/orders/{id}/acceptances` | 创建验收草稿 |
| `GET` | `/acceptances/{id}` | 验收详情 |
| `PUT` | `/acceptances/{id}` | 编辑草稿 |
| `POST` | `/acceptances/{id}/actions/submit` | 提交验收 |
| `POST` | `/acceptances/{id}/actions/void` | 受控作废 |
| `POST` | `/acceptances/{id}/discrepancies/{discrepancyId}/actions/resolve` | 差异闭环 |
| `GET` | `/orders/{id}/finance` | 发票、付款、凭证和来源摘要 |
| `POST` | `/orders/{id}/invoices` | 登记发票 |
| `POST` | `/orders/{id}/invoices/{invoiceId}/actions/post` | 登记发票入账 |
| `POST` | `/orders/{id}/invoices/{invoiceId}/actions/void` | 作废或红冲发票 |
| `POST` | `/orders/{id}/payments` | 登记付款 |
| `POST` | `/orders/{id}/payments/{paymentId}/actions/paid` | 登记付款完成 |
| `POST` | `/orders/{id}/payments/{paymentId}/actions/fail` | 登记付款失败 |
| `POST` | `/orders/{id}/payments/{paymentId}/actions/refund` | 登记退款 |
| `GET` | `/cases/{id}/close-check` | 实时关闭检查 |
| `POST` | `/cases/{id}/closure` | 关闭案件，要求 `If-Match` 和幂等键 |

#### 审计、导出与集成

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/audit-events` | 按案件、单据、用户、动作和时间查询 |
| `POST` | `/exports` | 创建异步导出任务 |
| `GET` | `/exports/{id}` | 导出进度和结果 |
| `POST` | `/exports/{id}/download-url` | 授权下载导出文件 |
| `POST` | `/integrations/finance/events` | 财务状态事件同步，HMAC 验签 |

### 6.6 关键命令载荷

材料审核通过：

```json
{
  "materialVersionId": "9685f0d5-2d62-4d3e-bff4-2179ee90fb39",
  "comment": "签字页和金额档位完整。"
}
```

报价导入：

```json
{
  "rfqId": "7a4c40a7-56ae-4a25-b3fe-26bdb2f4e041",
  "supplierId": "f9d6a247-5ec6-47c2-89f4-db87ee702e17",
  "externalQuoteNo": "EXT-Q-2026-00118",
  "quoteDate": "2026-12-10",
  "validUntil": "2027-01-10",
  "currency": "USD",
  "exchangeRate": "7.1234000000",
  "exchangeRateDate": "2026-12-10",
  "exchangeRateEvidenceId": "55f7dc4c-80b8-4a2e-aa1e-f7e70f648180",
  "attachmentId": "3f16db24-67de-462c-a4ac-b0a521ca0512",
  "paymentTerms": "30% prepayment, 70% after acceptance",
  "deliveryTerms": "DAP Shanghai",
  "expectedDeliveryDate": "2027-01-20",
  "lines": [
    {
      "rfqLineId": "ef0b8e6c-a822-4474-a331-e65506f7ecb8",
      "quantity": "10.000000",
      "unitPrice": "1240.5000",
      "taxRate": "0.1300",
      "leadTimeDays": 20,
      "compliance": "COMPLIANT",
      "deviationNote": null
    }
  ]
}
```

关闭案件：

```json
{
  "result": "COMPLETED",
  "conclusion": "全部货物验收合格，发票已入账并完成付款。",
  "deliveryPerformance": "ON_TIME",
  "qualityPerformance": "QUALIFIED",
  "followUp": null,
  "attachmentIds": [],
  "checkSnapshotHash": "b0a6b8e8c1e1fa3f7e92a6c3dbeef0f246f2ad4f6d5cf7e2e8d4a7b51d0c728f"
}
```

服务端必须重新计算关闭检查并比对 `checkSnapshotHash`；不一致返回 `CHECK_SNAPSHOT_STALE`，要求刷新确认。

### 6.7 事务、事件与外部调用

命令事务顺序固定为：

```text
认证与授权
→ 幂等占位
→ 加载聚合并校验版本
→ 锁定必要的父聚合行
→ 执行领域规则和来源校验
→ 写业务状态、明细、审计、案件事件
→ 写 Outbox
→ 保存幂等响应
→ 提交
```

- 对象存储、邮件、外部财务系统和 PDF 服务均不得在事务内同步调用。
- 文件上传使用预签名 URL，业务事务只绑定已确认且 `CLEAN` 的附件元数据。
- Outbox Worker 使用 `SELECT ... FOR UPDATE SKIP LOCKED` 批量领取，指数退避并记录最后错误。
- 外部系统事件按 `external_event_id` 去重；同一事件重复推送返回首次处理结果。
- 业务事件载荷只含 ID、版本、状态和最小必要字段；订阅方通过公开查询接口补齐数据。

## 7. 身份、权限与数据范围

### 7.1 身份模型

- 生产优先使用公司 OIDC/SSO，系统只保存 `subject`、显示名、邮箱、状态和必要的组织映射。
- 本地账号仅用于 SSO 未就绪的开发和过渡环境，上线前必须明确是否保留。
- 用户停用后，现有会话在令牌过期时失效；高风险动作每次检查用户状态，不仅依赖令牌签发时状态。
- 服务账号只用于财务同步、供应商名单导入和运维任务，必须绑定最小权限、独立凭据和来源 IP/签名校验。

### 7.2 角色基线

| 角色 | 主要职责 | 不应拥有 |
| --- | --- | --- |
| `APPLICANT` 申请人 | 创建、提交本人申请，上传材料，查看关联进度 | 材料审核、报价修改、财务登记 |
| `BUYER` 采购员 | 案件处理、询价、报价导入、评审、授标、订单、可授权验收 | 审核自己提交的材料、财务入账 |
| `PURCHASE_MANAGER` 采购负责人 | 材料审核、转交、关闭案件、只读业务查看 | 修改报价/授标金额、财务付款 |
| `RECEIVER` 验收人 | 被分配订单的验收和差异处理 | 修改来源、报价、授标和订单金额 |
| `FINANCE_CLERK` 财务状态登记人 | 登记或同步发票入账、付款和凭证 | 修改采购决策、验收结论 |
| `AUDITOR` 审计用户 | 全量只读查询和审计导出 | 业务修改、材料审核 |
| `ADMIN` 管理员 | 用户、角色、配置、模板、方式和扩展管理 | 默认访问业务数据 |
| `INTEGRATION` 集成账号 | 接收财务状态事件、导入外部名单 | 页面登录和人工业务操作 |

一个用户可拥有多个角色，但职责分离规则优先于角色叠加。管理员如需访问业务数据，必须额外授予业务只读或操作角色。

### 7.3 动作权限

权限编码格式为 `<resource>:<action>`，服务端集中注册并通过 `GET /me` 返回页面可用动作。页面隐藏按钮不是安全控制。

| 权限 | 申请人 | 采购员 | 采购负责人 | 验收人 | 财务登记人 | 管理员 | 审计 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `pr:create` | 是 | 可代填 | 否 | 否 | 否 | 否 | 否 |
| `pr:read` | 本人范围 | 授权范围 | 授权范围 | 关联范围 | 关联范围 | 配置范围 | 审计范围 |
| `pr:update` | 本人草稿 | 可代填草稿 | 否 | 否 | 否 | 否 | 否 |
| `pr:submit` | 本人申请 | 可代填 | 否 | 否 | 否 | 否 | 否 |
| `material:submit` | 本人申请 | 是 | 是 | 否 | 否 | 否 | 否 |
| `material:review` | 否 | 否 | 是且非本人提交 | 否 | 否 | 否 | 否 |
| `material:transfer` | 否 | 否 | 是 | 否 | 否 | 否 | 否 |
| `case:read` | 关联范围 | 授权范围 | 授权范围 | 关联范围 | 关联范围 | 配置范围 | 审计范围 |
| `case:manage` | 否 | 授权范围 | 否 | 否 | 否 | 否 | 否 |
| `rfq:manage` | 否 | 授权范围 | 否 | 否 | 否 | 否 | 否 |
| `quote:import` | 否 | 授权范围 | 否 | 否 | 否 | 否 | 否 |
| `award:manage` | 否 | 授权范围 | 否 | 否 | 否 | 否 | 否 |
| `order:manage` | 否 | 授权范围 | 否 | 否 | 否 | 否 | 否 |
| `acceptance:manage` | 否 | 可授权 | 否 | 被分配订单 | 否 | 否 | 否 |
| `finance:manage` | 否 | 否 | 否 | 否 | 是 | 否 | 否 |
| `close:execute` | 否 | 否 | 是 | 否 | 否 | 否 | 否 |
| `audit:read` | 本人/关联 | 关联范围 | 关联范围 | 关联范围 | 关联范围 | 否 | 全量只读 |
| `export:create` | 本人范围 | 授权范围 | 授权范围 | 关联范围 | 关联范围 | 否 | 审计范围 |
| `config:manage` | 否 | 否 | 否 | 否 | 否 | 是 | 否 |

### 7.4 数据范围

数据范围由服务端根据用户角色、组织成员关系和业务分配计算，不接受客户端传入范围覆盖。

| 范围 | 谓词示例 | 适用 |
| --- | --- | --- |
| `SELF` | `created_by = actorId` | 申请人 |
| `DEPT` | `dept_id IN (authorizedDeptIds)` | 部门角色 |
| `ORG` | `org_id IN (authorizedOrgIds)` | 公司级采购员、采购负责人 |
| `CATEGORY` | `category_id IN (authorizedCategoryIds)` | 跨部门品类采购员 |
| `ASSIGNED` | 材料/验收分配表存在 `assignee_id=actorId` | 采购负责人、验收人 |
| `ALL_AUDIT` | 无业务组织过滤，但只读 | 审计用户 |

对象级授权必须同时检查：

1. 动作权限是否存在。
2. 对象的 `org_id/dept_id/category_id` 是否落在数据范围。
3. 是否存在附加限制，例如材料审核分配、订单验收分配、案件关闭状态。
4. 是否存在职责分离冲突。

列表查询在 SQL 层拼接授权谓词；详情、附件、PDF、导出和写操作执行对象级检查。禁止“先查出再在页面判断”。

### 7.5 职责分离

- `material:review` 前比较 `material_version.submitted_by` 与当前用户；相等时返回 `SOD_VIOLATION`。
- 转交目标必须是启用的采购负责人，且不能是原材料提交人；通过同一规则再次校验。
- 申请人即使同时拥有采购负责人角色，也不能审核自己申请的任一材料。
- 验收人、财务登记人和采购员角色叠加时，仍不能互相覆盖金额来源；每个动作按最小权限单独授权。
- 管理员不能通过配置把自审开关改为允许；D-006 不提供例外。

### 7.6 敏感字段与导出

- 财务凭证、供应商联系人、预算信息和合同参考可按字段权限隐藏或脱敏。
- 导出仅包含请求者有权查看的字段和记录；导出任务保存筛选条件、记录数、文件哈希和下载审计。
- 审计导出不包含附件正文，只列出附件 ID、文件名、哈希和访问记录。
- 所有拒绝访问、越权尝试、批量导出和高风险配置变更写入安全审计。

## 8. 附件与文件安全

### 8.1 上传流程

```text
创建业务草稿
→ POST /attachments/upload-intents
→ 浏览器使用短期签名 URL 直传对象存储
→ POST /attachments/{id}/complete
→ 服务端 HEAD 校验大小和 MIME
→ 计算/比对 SHA-256
→ 异步病毒扫描
→ scan_status=CLEAN 后允许绑定提交
```

上传意图必须包含文件名、声明 MIME、字节数、SHA-256 和业务上下文。对象键由服务端生成：

```text
org/{orgId}/{yyyy}/{MM}/{attachmentId}
```

客户端不能指定 bucket、对象键、ACL 或公开访问策略。

### 8.2 文件状态

| 状态 | 含义 |
| --- | --- |
| `PENDING` | 已创建上传意图，尚未确认 |
| `UPLOADED` | 对象已存在，等待服务端校验 |
| `SCANNING` | 正在校验哈希和病毒 |
| `CLEAN` | 校验通过，可绑定业务 |
| `INFECTED` | 发现恶意内容，禁止访问和绑定 |
| `REJECTED` | MIME、大小、哈希或文件结构不符合要求 |
| `REVOKED` | 受控撤销访问，元数据保留 |

业务提交只接受 `CLEAN` 且属于当前组织、当前用户可用的附件。文件扫描未完成返回 `FILE_NOT_READY`。

### 8.3 格式和大小

- 默认允许：PDF、PNG、JPEG、DOCX、XLSX。
- ZIP 仅在配置允许且业务明确需要时开放；解压前限制文件数、总大小和压缩比，防止压缩炸弹。
- 禁止 HTML、SVG、JavaScript、可执行文件、宏启用文档和未知二进制。
- 默认最大 50 MB/文件；单个业务附件数量上限由配置控制。
- 以文件头嗅探结果为准，不信任扩展名和浏览器声明的 Content-Type。
- 下载时强制 `Content-Disposition: attachment`，并设置 `X-Content-Type-Options: nosniff`。

### 8.4 访问控制

每次下载都必须验证：

1. 用户已认证且启用。
2. 用户对附件关联业务对象有 `read` 权限和对应数据范围。
3. 附件状态为 `CLEAN`，未被撤销或隔离。
4. 案件关闭后仍允许有权限的只读访问。

签名下载 URL 默认 5 分钟有效，不能转发后长期使用。存储桶禁止公共读；服务端使用最小权限角色访问对象存储。

### 8.5 不可变与版本

- 申请提交、材料提交、报价确认、授标锁定、订单发布、验收提交、财务入账和案件关闭后，相关附件关系变为不可变。
- 替换文件必须新建附件和关联，不覆盖原对象或哈希。
- 同一业务上下文内相同 SHA-256 允许复用对象存储内容，但保留独立附件元数据和权限关系。
- 文件删除采用 `REVOKED` 和保留期策略，不直接删除数据库记录。
- 默认保留期按公司档案制度执行；制度未明确前按不少于 10 年设计，并支持法律保留标记。

### 8.6 存储与审计

- 对象存储开启服务端加密，优先使用公司 KMS 密钥。
- 生产开启对象版本化和跨可用区冗余；备份策略与数据库独立。
- 上传完成、扫描结果、绑定、下载授权、下载拒绝、撤销和保留期变更均进入审计。
- 文件元数据与对象存储不一致时进入对账任务，不能静默忽略。

## 9. 外部集成

### 9.1 集成边界

| 外部系统 | 方向 | MVP 方式 | 失败处理 |
| --- | --- | --- | --- |
| 供应商系统 | 入站 | 手工导入或定时拉取名单快照 | 整批校验失败回滚，返回错误行 |
| 外部报价系统 | 入站 | 采购员上传报价文件并登记外部编号 | 重复检测、人工修正、版本化 |
| 财务系统 | 入站 | 手工登记为主，预留签名事件接口 | 事件去重、死信、人工补偿 |
| 邮件服务 | 出站 | 通知适配器 | Outbox 重试，不影响业务事务 |
| 对象存储 | 双向 | 预签名上传、服务端下载 | 重试、对账、隔离 |
| OIDC/SSO | 入站 | 标准 OIDC | 登录失败提示，不建立本地绕行后门 |

### 9.2 供应商名单导入

请求字段：

```text
externalId | code | name | status | contacts[] | syncedAt
```

- `externalId` 为外部系统稳定唯一键；本系统不生成供应商账号。
- 导入先写入暂存区并逐行校验，再在单一事务中 upsert。
- 任何结构性错误使整批失败；业务告警行（例如联系人为空）可按配置降级为警告。
- 供应商状态使用快照，不因外部系统暂时不可用而清空。
- 历史报价保留供应商当时的名称和状态快照。

### 9.3 外部报价导入

- 报价文件先通过附件平台上传并扫描，再提交报价元数据。
- `externalQuoteNo` 在询价内唯一；重复导入同一编号且内容未变化时返回已有记录。
- 同一外部编号的新内容必须走 `/quotes/{id}/versions`，生成新版本并替代旧版本。
- 文件 SHA-256 与同询价内已有文件相同且外部编号不同，标记疑似重复并要求人工确认。
- 导入失败不得留下半条报价头、半组明细或已绑定但不可见的文件。
- 逾期、部分符合或供应商停用仍可留档，但 `effective=false` 并保存原因。

### 9.4 财务状态同步

财务系统事件请求头：

```http
X-Event-Id: fin-evt-20261212-000118
X-Timestamp: 1765506000
X-Signature: sha256=<hmac>
```

规则：

- 使用共享密钥或非对称密钥对 `timestamp + "." + rawBody` 验签。
- 时间戳偏差超过 5 分钟拒绝；`X-Event-Id` 必须等于请求体 `eventId`，全局唯一并保存原始载荷哈希。
- 事件按 `external_event_id` 去重，首次结果和状态码可重放。
- 事件只能引用已发布订单；找不到订单时返回 `422 UNKNOWN_ORDER_REFERENCE` 并进入人工映射队列。
- 外部事件中的金额、币种和外部引用必须与订单/发票规则一致；不一致拒绝并告警。
- 凭证可使用采购系统附件 ID，或外部系统提供的不可变凭证引用；二者都必须能定位到有效发票或付款凭证。
- 手工登记和同步记录以 `source_type` 区分，禁止相互覆盖。冲突进入财务对账队列。
- 已关闭订单收到冲正事件时不能直接改历史，必须创建受控更正任务并通知审计。

财务同步事件表 `fin.finance_inbox_event`：

| 字段 | 说明 |
| --- | --- |
| `id` | 内部 UUID |
| `external_event_id` | 外部事件唯一键 |
| `event_type` | 发票或付款事件类型 |
| `payload_hash` | 原始报文 SHA-256 |
| `signature_valid` | 验签结果 |
| `process_status` | `RECEIVED/PROCESSED/DUPLICATE/FAILED/DEAD_LETTER` |
| `order_id` | 匹配的订单 |
| `error_json` | 失败原因 |
| `received_at`、`processed_at` | 时间 |

### 9.5 事件目录

Outbox 事件使用稳定名称和版本：

| 事件 | 版本 | 主要载荷 |
| --- | --- | --- |
| `purchase-request.submitted` | v1 | requestId、number、orgId、deptId、amount、methodCode |
| `material.submitted` | v1 | reviewId、subjectType、subjectId、versionId |
| `material.returned` | v1 | reviewId、versionId、submitterId、reviewerId、comment |
| `material.approved` | v1 | reviewId、versionId、reviewerId |
| `case.created` | v1 | caseId、requestId、methodCode、strategyVersion |
| `case.stage-changed` | v1 | caseId、stageCode、from、to、gateResult |
| `rfq.published` | v1 | rfqId、caseId、deadlineAt |
| `quote.imported` | v1 | quoteId、rfqId、supplierId、versionNo、effective |
| `award.locked` | v1 | awardId、caseId、totalAmount、currency |
| `order.issued` | v1 | orderId、caseId、supplierId、totalAmount、currency |
| `acceptance.submitted` | v1 | acceptanceId、orderId、acceptedQty |
| `finance.invoice-posted` | v1 | orderId、invoiceId、amount、currency |
| `finance.payment-paid` | v1 | orderId、paymentId、amount、currency |
| `case.closed` | v1 | caseId、requestId、result、closedAt |
| `export.completed` | v1 | exportId、actorId、recordCount |

新增字段只能向后兼容；删除或改变语义必须发布新事件版本，并允许消费者并行订阅。

## 10. 采购方式与扩展运行时

### 10.1 采购方式注册

`ext.method_registry` 只登记元数据和策略版本，策略实现仍由受控代码提供：

| 字段 | 说明 |
| --- | --- |
| `code` | `RFQ`、`SOLE_SOURCE` 等稳定编码，不可复用 |
| `name` | 展示名称 |
| `strategy_version` | 策略契约版本 |
| `process_definition_version` | 阶段模板版本 |
| `status` | `DRAFT/ENABLED/DISABLED/DEPRECATED` |
| `capabilities_json` | 能力标识、页面插槽和来源类型 |
| `enabled_org_ids` | 启用组织，空表示按配置解释 |

状态规则：

- `DRAFT` 不能被申请选择。
- `ENABLED` 可用于新申请和新案件。
- `DISABLED` 不用于新案件，历史案件继续按创建时版本运行。
- `DEPRECATED` 不允许新引用，只保留查询和历史展示。

发布前必须校验策略 Bean 存在、契约测试通过、阶段模板有效、材料清单存在、页面插槽注册、订单来源适配器可执行。MVP 不提供可视化流程设计器。

### 10.2 策略契约

策略只返回方式差异，不直接写数据库。应用层负责持久化、权限、审计和事务：

| 能力 | 输入 | 输出 |
| --- | --- | --- |
| 申请字段 | 组织、方式版本 | 字段定义、默认值、校验器标识 |
| 提交校验 | 申请快照 | 错误、风险、所需材料代码 |
| 案件初始化 | 申请、政策版本 | 扩展记录、初始阶段、寻源策略 |
| 阶段定义 | 案件方式版本 | 阶段编码、顺序、进入/退出条件 |
| 能力与插槽 | 案件、用户权限 | 页面插槽、动作能力、摘要 |
| 证据完整性 | 案件、业务对象版本 | 缺失证据、风险、阻断项 |
| 授标来源 | 授标行 | 标准化来源引用 |
| 订单来源 | 授标行、订单上下文 | 可复制的来源字段和校验结果 |
| 关闭检查 | 案件、订单、财务 | 附加风险和阻断项 |
| 报表摘要 | 案件查询模型 | 方式标签和专属摘要 |

策略接口必须版本化。新增字段只能向后兼容；语义变化通过新 `strategy_version` 和新案件使用，历史案件固定旧版本。

### 10.3 Hook 分类

#### 事务内同步 Hook

允许：

- 增加字段默认值。
- 增加业务校验错误或风险提示。
- 解析可审核的采购负责人。
- 返回方式专属证据和来源校验结果。

禁止：

- 调用外部 HTTP、邮件、对象存储或生成 PDF。
- 直接更新核心表或绕过应用服务。
- 长时间计算、随机结果或读取可变全局状态。
- 覆盖其他 Hook 已确认的关键字段。

同步 Hook 默认超时 200 ms；超时按策略阻止或降级为风险。

#### 事务后异步 Hook

用于通知、搜索同步、外部系统调用、导出和报表刷新。由 Outbox Worker 调用，失败可重试。

### 10.4 Hook 注册与失败策略

| 字段 | 说明 |
| --- | --- |
| `extension_code` | 扩展唯一标识 |
| `hook_type` | 枚举扩展点 |
| `order_no` | 固定执行顺序 |
| `failure_policy` | `BLOCK/WARN/RETRY/DEAD_LETTER` |
| `timeout_ms` | 超时 |
| `version` | 扩展版本 |
| `status` | `ENABLED/DISABLED` |

规则：

- 同一 Hook 类型按 `order_no + extension_code` 稳定排序。
- 每个 Hook 的执行结果、耗时、错误和版本写入 `ext.hook_execution`。
- 同步 Hook 失败时，`BLOCK` 转成用户可解释的校验错误；`WARN` 记录风险并继续。
- 异步 Hook 默认 `RETRY`，超过次数进入 `DEAD_LETTER` 并提供管理员重放。
- Hook 不得修改其输入快照；需要补充数据时通过公开查询接口读取。
- 关键金额、状态、来源和权限不能由多个 Hook 无优先级覆盖。

### 10.5 扩展字段

- `ext.field_definition` 定义实体、字段编码、数据类型、必填、可见、可编辑和校验规则。
- 简单扩展值保存于 `ext.entity_extension_value`，使用 `(entity_type, entity_id, field_code)` 唯一键。
- 高频筛选、独立生命周期、需要权限控制或强关联的数据必须建扩展表，不塞入通用 JSON。
- 字段编码发布后不可改名和改类型；废弃字段保留历史值。
- 扩展字段值必须与核心快照一起保存版本，关闭后只读。
- 页面布局由 `ext.form_layout` 版本控制，历史案件按创建时布局版本渲染摘要。

扩展值表：

| schema | 表 | 关键字段 |
| --- | --- | --- |
| `ext` | `entity_extension_value` | id、entity_type、entity_id、field_code、value_text、value_number、value_date、value_json、version |

### 10.6 扩展发布与回滚

发布顺序：

```text
校验策略/Hook 版本
→ 备份配置
→ 执行数据库迁移
→ 写入扩展注册和配置版本
→ 清缓存
→ 健康检查
→ 启用新版本
```

- 核心代码回滚必须兼容已经执行的前向迁移。
- 方式、Hook、字段和布局都保留历史版本；停用不等于删除。
- 配置发布进入审计，包含发布人、差异摘要、影响组织和回滚说明。
- 扩展错误不能导致核心事务半完成；必要时通过 Outbox 补偿。

## 11. 数据库迁移策略

### 11.1 工具与目录

- 使用 Alembic，迁移脚本位于 `backend/migrations/versions`，按 revision 链条管理。
- 命名：`yyyyMMddHHmm_short_description.py`；每个 revision 必须写明 upgrade/downgrade 或明确禁止降级。
- 迁移可混合 SQLAlchemy DDL 与受控原生 SQL；按 schema 拆分表定义，禁止跨 schema 隐式写入。
- 生产只允许前向迁移，不在迁移脚本中做不可控的大表重写或长时间锁表。
- `alembic revision --autogenerate` 结果必须人工审查，禁止直接把生成脚本视为正确迁移。
- 应用启动前由独立任务执行 `alembic upgrade head`；业务实例不并发抢跑迁移。

### 11.2 兼容式变更

采用 expand migrate contract：

```text
新增可空列/新表
→ 部署兼容新旧的代码
→ 后台分批回填
→ 校验数据
→ 切换到新读写路径
→ 后续版本删除旧列或旧路径
```

- 不在同一发布中“先删旧列再上新代码”。
- 大表加索引使用并发索引；回填分批提交并记录进度。
- 默认值、约束和枚举值扩展先保证旧数据可读取。
- 历史迁移必须可从空库和上一稳定版本执行。
- 迁移失败保留事务回滚和可重试状态；涉及非事务 DDL 时提供人工恢复脚本。

### 11.3 配置迁移

- 金额档位、模板、材料清单和方式定义使用版本表，不直接改已发布记录。
- 配置迁移记录 `from_version/to_version`、执行人、时间和差异摘要。
- 在途案件固定在创建时使用的方式、政策、模板和材料清单版本。
- 迁移前后执行引用完整性检查，避免历史案件指向被删模板或清单。

## 12. 测试策略

### 12.1 测试层次

| 层次 | 工具建议 | 覆盖内容 |
| --- | --- | --- |
| 单元测试 | pytest、pytest-cov、freezegun、Hypothesis | 状态迁移、金额/汇率、数量累计、职责分离、业务规则 |
| 领域集成测试 | pytest-asyncio、Testcontainers for Python、PostgreSQL | SQLAlchemy 事务、行锁、唯一键、审计、Outbox、附件元数据 |
| API 契约测试 | httpx ASGITransport、OpenAPI validator、Schemathesis | 请求响应、错误码、权限、幂等、并发 |
| 前端组件测试 | Vitest、Testing Library | 表单、状态展示、风险提示、权限动作 |
| 端到端测试 | Playwright | 两条采购主流程、退回补件、分批验收、财务关闭 |
| 安全测试 | OWASP ZAP、权限用例集 | 水平/垂直越权、附件、导出、CSRF/CORS、注入 |
| 性能测试 | k6 或 Gatling | 100k 申请列表、详情、导出、并发下单/验收 |
| 迁移测试 | Alembic + 测试库快照 | 空库、上一版本、回填、重复执行和降级保护 |

### 12.2 必须自动化的业务不变量

- 授标累计数量不超过申请量和报价可供量。
- 订单累计数量不超过授标量。
- 验收累计有效数量不超过订单量，超交只能进入异常流程。
- 同一申请重复提交请求只创建一个案件。
- 同一外部报价编号重复导入不产生重复版本。
- 同一材料提交人不能通过任何路径审核自己的材料。
- 关闭时发票未入账或付款未完成必定返回 `CLOSE_BLOCKED`。
- 关闭后所有写接口返回 `CASE_CLOSED`。
- 跨币种折算使用锁定的汇率和汇率日期，修正汇率生成新比价版本。
- 任一订单行可以沿来源链追溯到申请行，且引用版本有效。

### 12.3 AC 自动化映射

| AC | 自动化层级 | 关键断言 |
| --- | --- | --- |
| AC-001 | E2E + API | 询比价从申请到财务关闭全链路成功 |
| AC-002 | E2E + API | 单一来源材料、价格依据、订单和关闭成功 |
| AC-003 | E2E | 退回意见保留，补件版本不覆盖旧材料 |
| AC-004 | API + E2E | 修订产生新版本，旧版本不可被当前授标引用 |
| AC-005 | API + E2E | 多供应商拆分授标生成多张订单 |
| AC-006 | API + E2E | 两次验收累计正确，订单状态最终完成 |
| AC-007 | API + 安全测试 | 列表、详情、附件、导出均拒绝越权 |
| AC-008 | 集成测试 | 在途案件固定旧政策版本 |
| AC-009 | API + DB 断言 | 订单行来源链完整可查询 |
| AC-010 | API | 审计导出包含材料、财务和状态事件 |
| AC-011 | 契约测试 | 两方式共用公共用例，无方式分支复制 |
| AC-012 | 集成测试 | 测试方式策略可注册、可停用、历史可读 |
| AC-013 | API + E2E | 外部报价去重、版本、币种和汇率完整 |
| AC-014 | E2E + API | 未入账/未付款阻断关闭，补齐后成功关闭 |

### 12.4 测试数据与环境

- 使用测试数据工厂构造组织、部门、角色、供应商、政策、申请和订单，不使用生产数据。
- 金额边界覆盖 99999.99、100000、499999.99、500000、1999999.99、2000000。
- 日期边界覆盖截止前 1 秒、截止时刻、截止后 1 秒、有效期当天和过期当天。
- 并发测试至少覆盖重复提交、两个审核人同时操作、两个采购员同时下单/验收。
- 外部集成使用 pytest mock/respx 或本地模拟器；契约测试样本与生产事件版本一致。

### 12.5 质量门禁

- 后端单元测试覆盖率不低于 80%，核心领域规则和状态机不低于 90%。
- 前端核心表单和状态组件有组件测试；主流程有 E2E。
- 所有 API 错误路径、权限负例和幂等重试有自动化用例。
- Ruff、mypy/pyright、import-linter、依赖漏洞扫描、Secret 扫描和许可证检查通过。
- 性能门槛：100k 申请下常用列表 P95 不超过 2 秒；导出异步启动不超过 2 秒。
- 每次发布必须能证明迁移、回滚/前滚、备份恢复和审计导出可用。

## 13. 部署与运行

### 13.1 环境

| 环境 | 用途 | 数据 |
| --- | --- | --- |
| `dev` | 本地开发，Docker Compose | 合成数据 |
| `test` | 自动化集成和 E2E | 每次重建的合成数据 |
| `staging` | UAT、迁移演练、性能预检 | 脱敏或合成数据 |
| `prod` | 正式业务 | 生产数据，严格权限和审计 |

开发 Compose 至少包含：应用、Worker、PostgreSQL、MinIO、MailHog、可选 OIDC 模拟器。生产使用公司数据库、对象存储、SMTP 和 OIDC。

本地和后端构建统一使用 Python 3.13 + `uv`：

```text
uv sync --frozen
uv run uvicorn caigou.main:app --reload
uv run alembic upgrade head
```

### 13.2 运行时拓扑

```mermaid
flowchart LR
    LB[HTTPS 入口/负载均衡] --> APP[应用实例]
    APP --> PG[(PostgreSQL 16)]
    APP --> S3[(S3 兼容对象存储)]
    APP --> OIDC[OIDC/SSO]
    APP --> SMTP[SMTP]
    W[Outbox Worker] --> PG
    W --> S3
    W --> SMTP
    OBS[日志/指标/追踪] --- APP
    OBS --- W
```

- 应用和 Worker 使用同一镜像、不同启动配置；Worker 可水平扩展但必须使用 `SKIP LOCKED` 和事件租约。
- FastAPI 使用 Uvicorn 启动；容器内默认单进程，多副本扩缩容，避免同一容器内多 worker 抢占迁移和后台任务。
- Worker 启动命令使用 `python -m caigou.worker`，不能与 Web 实例共用进程生命周期。
- 生产镜像使用 `python:3.13-slim` 或公司等价基础镜像，非 root 运行，固定依赖锁文件。
- 生产至少两个应用实例；数据库和对象存储使用托管高可用或等价方案。
- 反向代理终止 TLS，限制请求体大小、超时和上传路径。
- SPA 静态资源可由对象存储/CDN 或同一入口提供；API 与页面同域，减少 CORS 复杂度。

### 13.3 配置和密钥

- 环境配置通过环境变量或配置中心注入，不写入镜像和仓库。
- 数据库密码、S3 密钥、邮件密码、OIDC secret 和财务 HMAC 密钥使用 Secret 管理。
- 配置项有环境、版本、变更人和生效时间；高风险配置变更进入审计。
- 生产禁止默认管理员密码、默认加密密钥和调试端点。

### 13.4 健康检查与发布

- `/health/live` 只检查进程存活。
- `/health/ready` 检查数据库、Alembic 版本、对象存储可用和关键配置加载。
- 发布前执行迁移预检、备份确认和配置差异检查。
- 应用采用滚动或蓝绿发布；数据库迁移保持旧版本可读。
- 回滚优先回滚应用镜像；数据库使用前向修复，不依赖破坏性回退。
- 发布后执行冒烟：登录、列表、详情、附件上传、材料提交、报价导入、关闭检查。

### 13.5 监控与告警

关键指标：

- HTTP 请求量、错误率、P95/P99、数据库连接池和慢查询。
- 关键命令成功率、状态冲突率、幂等重放率、乐观锁冲突率。
- Outbox 积压、失败数、最老未发送事件、死信数。
- 文件上传失败、扫描失败、隔离文件数、下载拒绝数。
- 财务同步事件接收、重复、失败和人工映射队列。
- 关闭检查阻断分布、材料审核等待时长、逾期订单数。

告警至少覆盖：5xx 错误率、数据库不可用、迁移失败、Outbox 积压超过阈值、扫描队列阻塞、财务同步死信、备份失败和磁盘/对象存储容量异常。

### 13.6 日志、审计与追踪

- 日志使用结构化 JSON，包含 `traceId`、`requestId`、`actorId`、`orgId`、`action` 和结果。
- 不记录完整令牌、密码、身份证号、银行账号和附件正文。
- 审计事件独立于应用日志，追加写并定期归档。
- 前端请求携带追踪 ID，后端向下游传播；外部集成记录请求 ID 和事件 ID。

### 13.7 备份与恢复

- PostgreSQL 每日全量 + 持续 WAL 归档或托管等价能力，目标 RPO 不超过 15 分钟。
- 对象存储开启版本化和跨区冗余，附件元数据与对象按同一保留策略备份。
- 目标 RTO 不超过 4 小时；至少每季度做一次恢复演练。
- 恢复后执行数据一致性检查：申请-案件-授标-订单-验收-财务来源链、附件哈希和审计完整性。
- 备份恢复和演练结果进入运维记录，不修改业务审计。

## 14. 代码仓库与模块目录

### 14.1 仓库形态

MVP 使用单仓库管理后端、前端、数据库迁移和部署资产，避免前后端契约漂移：

```text
caigou/
  backend/
    pyproject.toml
    uv.lock
    alembic.ini
    migrations/
      env.py
      versions/
    src/caigou/
      main.py
      worker.py
      api/
        router.py
        deps.py
        errors.py
      core/
        config.py
        security.py
        logging.py
        time.py
      db/
        base.py
        session.py
        types.py
      platform/
        iam/
        doc/
        audit/
        config/
        notify/
      domain/
        request/
        review/
        case/
        sourcing/
        decision/
        order/
        fulfillment/
        finance/
        close/
        report/
        extension/
      application/
        commands/
        queries/
        services/
    tests/
      unit/
      integration/
      api/
      e2e/
  frontend/
    package.json
    src/
      app/
      shared/
      features/
        purchase-requests/
        material-reviews/
        cases/
        sourcing/
        awards/
        orders/
        acceptances/
        finance/
        closures/
        administration/
  infra/
    compose/
    docker/
    deployment/
  docs/
  openapi/
```

Python 包根使用 `caigou`；公司最终包名确认后可整体替换一次，不在模块内散落别名。

### 14.2 后端模块规则

- `platform/*` 不依赖任何业务域模块；业务域通过公开接口使用平台能力。
- `domain/*` 不依赖 FastAPI、React、外部 SDK 和 `application/*`。
- `api/*` 负责路由、Pydantic DTO、认证依赖、异常映射和用例装配，不承载领域规则。
- `worker.py` 负责 Outbox、扫描回调、导出、通知和定时任务，复用领域应用服务。
- 模块只能通过公开应用服务、查询接口、事件和 ID 引用协作，不跨模块直接写表。
- SQLAlchemy 模型和 Repository 放各模块基础设施层；领域对象不继承 ORM Model，不使用 Active Record。
- 一个请求或命令对应一个显式事务边界；禁止在路由中直接 `commit`、持有跨请求 Session 或隐式懒加载。
- 共享代码只放真正的值对象、错误类型、时钟和 ID 生成器，禁止建立“万能 common”。
- `import-linter`、Ruff 和类型检查检查模块依赖；数据库权限或代码扫描禁止跨 schema 写入。

### 14.3 前端模块规则

- `features/*` 按业务域组织，页面只调用 typed API client。
- 共享组件放 `shared/ui`，业务组件不反向依赖管理页面。
- 权限动作由服务端 `allowedActions` 驱动，前端只负责展示和防误操作。
- 金额、数量和汇率使用 decimal 字符串工具，禁止 `Number` 直接计算。
- 方式专属页面通过插槽和能力标识加载，不在公共页面散落方式编码判断。
- OpenAPI 生成类型或契约测试防止前后端字段漂移。

### 14.4 分支与发布

- 主分支保持可构建，功能通过短生命周期分支和 Pull Request 合入。
- 每个 PR 必须关联任务 ID 和 AC；涉及状态机、权限、迁移或财务规则时必须更新设计文档。
- 变更日志按模块和数据库迁移记录；发布标签使用 `vX.Y.Z`。
- 不提交密钥、生产数据、构建产物和本地环境文件。

## 15. 技术风险与待确认输入

### 15.1 技术风险

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| 前端、数据库和部署平台尚未正式确认 | 部分脚手架和部署返工 | 后端已锁定 Python/FastAPI；其余按本文默认基线推进 |
| SQLAlchemy async Session 使用不当 | 事务边界混乱、懒加载异常、并发锁失效 | Repository 统一管理 Session；禁止隐式 IO；事务和锁集成测试 |
| Python 动态类型导致模块边界漂移 | 跨层调用、运行期错误 | mypy/pyright、import-linter、Ruff 和 PR 检查 |
| OIDC 声明和组织映射未定 | 权限和数据范围偏差 | 先定义 Principal 接口，接入时只替换适配器 |
| 对象存储和 KMS 未定 | 附件安全与成本不确定 | 使用 S3 兼容抽象，开发和预发用 MinIO |
| 外部供应商/报价格式未定 | 导入适配和字段映射返工 | 先实现手工上传和标准请求，格式适配器隔离 |
| 财务系统状态模型未定 | 同步映射与关闭门槛风险 | MVP 手工登记优先；事件接口使用独立映射和死信 |
| 金额、汇率和税基口径复杂 | 比价和关闭金额不一致 | 值对象、服务端重算、快照和边界测试先行 |
| 材料模板/清单未提供 | 材料审核无法完整验收 | 先以占位模板和配置版本开发，业务提供后迁移 |
| 100k 列表与导出性能 | 页面超时、数据库压力 | 查询模型、组合索引、异步导出、压测门禁 |
| 附件病毒扫描和预览滥用 | 安全事件 | 隔离桶、扫描后绑定、强制下载、格式白名单 |
| 关闭后更正需求 | 审计与只读冲突 | 独立更正流程、原因、审计，不直接改历史 |
| 扩展被当成低代码平台 | 范围膨胀 | MVP 仅受控注册、Hook 和扩展字段，不做可视化设计器 |

### 15.2 不阻塞开发的默认假设

| 项目 | 默认假设 | 确认后影响 |
| --- | --- | --- |
| 运行时 | Python 3.13 + uv + Uvicorn | 公司基础镜像和依赖源 |
| 身份 | 公司 OIDC，标准 `sub/email/name/groups` | 组织映射和组到角色映射 |
| 对象存储 | S3 兼容，服务端加密，私有桶 | 供应商、KMS、区域和保留策略 |
| 邮件 | SMTP 或公司邮件 API | 发送适配器和退信处理 |
| 财务 | MVP 手工登记 + 预留 HMAC 事件 | 事件字段、状态映射和对账 |
| 供应商 | 外部系统为准，本系统快照 | 导入格式、同步频率和停用语义 |
| 时区 | 业务展示 `Asia/Shanghai`，数据库 UTC | 多时区组织或跨时区用户 |
| 附件保留 | 默认不少于 10 年 | 法务/档案制度和清理任务 |
| 部署 | Docker 镜像 + Compose 开发 + 容器平台生产 | 具体平台、域名、TLS 和负载均衡 |

### 15.3 进入编码前必须解决

1. 确认 Python 3.13、uv、Node.js 版本和公司基础镜像可用。
2. 确认首个环境的数据库、对象存储、SMTP 和 OIDC 参数。
3. 确认项目包名、代码托管地址和 CI/CD 平台。
4. 确认财务手工登记的字段清单和凭证类型。
5. 确认金额本位币、汇率精度和税率小数位。
6. 提供申请、单一来源、定标、超额和关闭材料模板的初版。
7. 提供至少一份脱敏外部报价文件和供应商名单样例。

## 16. Sprint 0 交付追踪

### 16.1 E00 任务状态

| 任务 | 状态 | 证据 |
| --- | --- | --- |
| E00-01 业务决策收口 | 已完成 | `docs/05-采购系统MVP业务决策记录.md` |
| E00-02 技术栈与部署基线 | 后端已确认，环境待确认 | 本文第 1、13、15 节 |
| E00-03 模块与仓库边界 | 已完成 | 本文第 2、14 节 |
| E00-04 核心领域模型与状态机 | 已完成 | 本文第 3～5 节 |
| E00-05 API 与错误契约 | 已完成骨架 | 本文第 6 节、`openapi/purchase-api.v1.yaml` |
| E00-06 关键页面原型 | 未开始 | 需产品/UX 走查 |
| E00-07 安全、测试与交付基线 | 基线完成，原型后复核 | 本文第 7～13 节 |

### 16.2 技术基线完成标准

- 状态、材料、财务和关闭口径与 D-001～D-009 一致。
- 每个关键动作有权限、事务、幂等、并发、审计和事件边界。
- 行级来源链在数据模型、API 和测试中均有约束。
- 外部报价和财务同步有去重、失败和补偿方案。
- 权限矩阵覆盖页面、列表、详情、附件、导出和集成。
- 数据库迁移、测试、部署、监控、备份和回滚可执行。
- OpenAPI 骨架能作为前后端联调的第一份契约。

### 16.3 下一阶段

1. 完成关键页面原型和字段走查，关闭 E00-06。
2. 完善 Python/FastAPI 工程骨架、前端骨架、CI 和本地 Compose，完成 E01-01。
3. 建立 IAM、附件、审计、Outbox 和幂等基础表，启动 E01-02～E01-05。
4. 用第一条纵向切片验证：创建申请 → 提交 → 生成材料事项 → 幂等创建案件。

