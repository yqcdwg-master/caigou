# SPEC-03-01 基础数据与供应商 技术方案

| 项目 | 内容 |
| --- | --- |
| 任务号 | SPEC-03-01 |
| Revision | 2 |
| Spec | SPEC-03-base-data-and-suppliers |
| 阶段 | 技术方案（design） |
| 角色 | TL |
| 状态 | 待用户 `确认技术方案` |
| 日期 | 2026-12-12 |
| 上游需求 | `docs/delivery/SPEC-03-01/requirements.md`（SHA-256 `3bac93e330f717be2ddce50f983ff43abef2b98772f415b120d4ffcc8cf9120f`） |

> 本文只做技术方案、接口/数据设计、权限与测试策略，不写产品代码、测试代码、迁移文件或前端组件。用户已确认的业务口径（Q1～Q6）不在本文改变；涉及口径的技术解释在 §9 明确列出。

## 1. 方案概述

### 1.1 目标与边界

本方案交付 `base` schema 的供应商名单快照、采购类别、计量单位、币种、手工汇率依据和交付地点，以及对应的权限、审计、前端查询/维护和迁移测试。供应商主数据仍由外部系统管理，本系统只保存名单快照；不建设供应商账号、门户、自动同步、附件平台、通用幂等中间件或下游采购业务。

### 1.2 总体结构

```text
前端 React + antd + TanStack Query
  ├─ /base/suppliers              供应商列表（状态风险、同步时间）
  ├─ /base/suppliers/import       JSON 名单导入（逐行错误、整批回滚）
  ├─ /base/data/{type}            类别/单位/币种/地点查询与维护
  └─ /base/fx-rates               手工汇率依据查询与登记
        │  camelCase JSON / decimal string / problem+json / ETag+If-Match
        ▼
FastAPI /api/v1
  ├─ api/suppliers.py             supplier:read / supplier:import
  ├─ api/base_data.py             base_data:read / base_data:manage
  └─ api/fx_rates.py              fx_rate:read / fx_rate:register
        ▼
platform/base（应用服务 + 仓储 + 值对象 + 导入校验）
  ├─ service.py                   用例、事务、审计、数据范围
  ├─ importing.py                 导入校验、排序、单事务 upsert
  ├─ repository.py                SQLAlchemy 查询/写入
  ├─ models.py                    base schema ORM
  ├─ values.py                    枚举、编码/十进制/联系人匹配键校验
  └─ permissions.py               SPEC-03 权限注册与角色授权扩展
        ▼
PostgreSQL 16  base schema（迁移 20261212_0003）
```

### 1.3 关键取舍

| 决策点 | 采用方案 | 备选方案 | 取舍理由 |
| --- | --- | --- | --- |
| 供应商导入校验 | 内存逐行校验 + 单事务 upsert | 先写暂存表再校验 | 单批上限 1000 行，纯校验可在开事务前完成；不新增暂存表、清理任务和第二套失败路径，仍满足 NFR-015 整批回滚 |
| 导入整批语义 | 结构性错误 → 422，零写入 | 部分成功 + 失败明细 | 需求 AC-03 明确禁止半批数据；部分成功会让采购员误判名单完整性 |
| 供应商并发重试 | `external_id` 唯一约束 + `ON CONFLICT` + 确定性排序 | 通用 `Idempotency-Key` 表 | 通用幂等属于 SPEC-05；按外部稳定标识 upsert 已能保证同键只一行 |
| 联系人去重 | `(supplier_id, match_key)` 唯一 + `is_current` 标记 | 每次物理删除重建 | 不物理删除，保留历史；重复导入不产生重复联系人 |
| 基础数据接口 | `/base-data/{type}` 类型注册表 | 四套完全独立的路径 | 读取契约统一，减少重复；写入按类型做字段白名单和校验，不接收任意 JSON |
| 汇率精度 | `numeric(20,10)` + JSON 字符串 | 浮点数/JavaScript number | D-008、BR-05；字符串端到端避免 IEEE 754 改变数值 |
| 业务审计 | 与业务写入同一事务 | 独立事务异步写 | 业务成功则审计必成功；失败整体回滚，避免“改了但没留痕” |
| 拒绝访问审计 | 复用现有独立短事务 `audit.audit_event` | 并入业务事务 | 拒绝请求本身没有业务事务；独立写入保证拒绝留痕不被回滚 |
| 主键生成 | `uuid` 类型，应用层生成 UUIDv4（沿用现有代码） | 引入 UUIDv7 依赖 | 现有 SPEC-01/02 均使用 uuid4 且无 UUIDv7 依赖；ID 对外始终是 UUID 字符串，UUIDv7 作为平台统一升级项 |

### 1.4 模块与文件边界

| 层 | 路径 | 职责 |
| --- | --- | --- |
| ORM/值对象 | `backend/src/caigou/platform/base/models.py`、`values.py` | `base` 表映射、状态枚举、编码/十进制/联系人匹配键校验 |
| 权限 | `backend/src/caigou/platform/base/permissions.py` | 注册 6 个 SPEC-03 权限，向 IAM 追加角色授权 |
| 仓储 | `backend/src/caigou/platform/base/repository.py` | 列表查询、详情、upsert、联系人同步、版本更新 |
| 应用服务 | `backend/src/caigou/platform/base/service.py` | 用例、事务、数据范围、审计 |
| 导入 | `backend/src/caigou/platform/base/importing.py` | 批次结构校验、逐行错误、排序 upsert、警告 |
| 种子 | `backend/src/caigou/platform/base/seed.py`、`backend/src/caigou/cli/seed_base_data.py` | 幂等开发/测试种子，生产环境拒绝 |
| API | `backend/src/caigou/api/suppliers.py`、`base_data.py`、`fx_rates.py` | 路由、请求/响应模型、权限依赖、problem+json |
| 迁移 | `backend/migrations/versions/20261212_0003_base.py` | 新增 `base` schema 与 7 张表 |
| 前端 | `frontend/src/shared/api/suppliers.ts`、`baseData.ts`、`fxRates.ts`；`frontend/src/app/pages/` | 类型化 API client、页面、动作门禁、错误展示 |

`caigou.platform.base.__init__` 导入 `permissions` 以触发注册；`caigou.main` 与 `caigou.cli.bootstrap_iam` 显式导入 `caigou.platform.base`，保证 Web 进程和引导命令都能看到 SPEC-03 权限。禁止在业务模块内直接读取 JWT/claims 或按角色名称推断权限。

## 2. 数据设计

### 2.1 通用约定

- schema：全部新表位于 `base`；IAM、审计、Outbox 表不变。
- 主键：`uuid`，应用层生成（本 Spec 沿用现有 `uuid.uuid4()`；对外只暴露 UUID 字符串）。
- 时间：`timestamptz`，默认 `now()`；界面按公司时区展示。
- 金额/数量/汇率：本 Spec 只有汇率，`numeric(20,10)`；JSON 一律十进制字符串，禁止浮点。
- 状态：`varchar + CHECK`，应用层集中枚举；不使用 PostgreSQL 原生 enum。
- 物理删除：不提供删除 API；基础数据用 `status`，联系人用 `is_current`，供应商不删除。
- 乐观锁：所有可维护表保存 `version`，每次更新 +1；`If-Match` 校验。
- 外键：统一 `ON DELETE RESTRICT`，即使当前没有删除入口也阻止误删引用数据。

### 2.2 表：`base.supplier`

供应商名单快照，全局共享（Q2）。不保存组织归属。

| 列 | 类型 | 可空 | 默认 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | `uuid` | 否 | 应用生成 | 主键 |
| `external_id` | `varchar(128)` | 否 | — | 外部系统稳定唯一键；导入幂等键 |
| `code` | `varchar(64)` | 否 | — | 供应商编码；不要求全局唯一，仅索引 |
| `name` | `varchar(200)` | 否 | — | 供应商名称 |
| `unified_credit_code` | `varchar(64)` | 是 | `NULL` | 统一社会信用代码 |
| `status` | `varchar(32)` | 否 | — | `ACTIVE` / `INACTIVE` / `BLACKLISTED` |
| `synced_at` | `timestamptz` | 否 | — | 外部快照同步时间；用于陈旧快照判断 |
| `version` | `integer` | 否 | `1` | 乐观锁版本；联系人变化也递增 |
| `created_at` | `timestamptz` | 否 | `now()` | 创建时间 |
| `updated_at` | `timestamptz` | 否 | `now()` | 更新时间 |
| `created_by` | `uuid` | 是 | `NULL` | 首次导入操作人 |
| `updated_by` | `uuid` | 是 | `NULL` | 最近导入操作人 |

约束与索引：

| 名称 | 类型 | 定义 |
| --- | --- | --- |
| `pk_supplier` | 主键 | `(id)` |
| `uq_supplier_external_id` | 唯一 | `(external_id)` |
| `ck_supplier_status` | CHECK | `status IN ('ACTIVE','INACTIVE','BLACKLISTED')` |
| `ck_supplier_external_id_not_blank` | CHECK | `btrim(external_id) <> ''` |
| `ck_supplier_code_not_blank` | CHECK | `btrim(code) <> ''` |
| `ck_supplier_name_not_blank` | CHECK | `btrim(name) <> ''` |
| `ix_supplier_status_name` | 索引 | `(status, name)` |
| `ix_supplier_synced_at` | 索引 | `(synced_at DESC)` |
| `ix_supplier_code` | 索引 | `(code)` |

说明：`external_id` 是唯一幂等键；`code` 不设唯一，避免外部名单短暂出现重复编码时整批失败。关键词查询使用 `ILIKE` 同时匹配 `name/code/external_id/unified_credit_code`，MVP 供应商量级按万级以内设计，不引入 `pg_trgm` 扩展；若后续量级增长，另开性能任务。

### 2.3 表：`base.supplier_contact`

供应商业务联系人快照；不含门户账号、密码或登录信息。

| 列 | 类型 | 可空 | 默认 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | `uuid` | 否 | 应用生成 | 主键 |
| `supplier_id` | `uuid` | 否 | — | FK → `base.supplier(id)` |
| `name` | `varchar(200)` | 否 | — | 联系人姓名 |
| `email` | `varchar(320)` | 是 | `NULL` | 邮箱；应用层校验格式 |
| `phone` | `varchar(50)` | 是 | `NULL` | 电话；应用层校验字符集 |
| `match_key` | `varchar(320)` | 否 | — | 去重键：有邮箱用 `EMAIL:<lower(email)>`，否则 `NAME:<规范化姓名>` |
| `is_primary` | `boolean` | 否 | `false` | 主联系人标记 |
| `is_current` | `boolean` | 否 | `true` | 当前快照是否包含该联系人；历史行保留 |
| `version` | `integer` | 否 | `1` | 行版本 |
| `created_at` | `timestamptz` | 否 | `now()` | 创建时间 |
| `updated_at` | `timestamptz` | 否 | `now()` | 更新时间 |

约束与索引：

| 名称 | 类型 | 定义 |
| --- | --- | --- |
| `pk_supplier_contact` | 主键 | `(id)` |
| `fk_supplier_contact_supplier` | FK | `supplier_id → base.supplier(id) ON DELETE RESTRICT` |
| `uq_supplier_contact_match` | 唯一 | `(supplier_id, match_key)` |
| `uq_supplier_contact_primary` | 部分唯一 | `(supplier_id) WHERE is_primary AND is_current` |
| `ck_supplier_contact_name_not_blank` | CHECK | `btrim(name) <> ''` |
| `ck_supplier_contact_match_key_not_blank` | CHECK | `btrim(match_key) <> ''` |
| `ix_supplier_contact_current` | 索引 | `(supplier_id, is_current)` |

联系人匹配与主联系人规则（TL 技术决定）：

- 同一供应商内 `match_key` 唯一；同一批次出现重复 `match_key` 视为结构性错误，返回 422。
- 同一供应商最多一个 `is_primary AND is_current` 的联系人；批次内出现多个 `isPrimary=true` 视为结构性错误。
- 允许没有主联系人；对 `ACTIVE` 供应商无联系人、或无主联系人，导入成功但返回警告。
- 新快照中不存在的联系人置 `is_current=false`，不物理删除；再次出现时复用同一行并恢复 `is_current=true`。
- 更新主联系人前先清除该供应商现有主联系人标记，再设置新主联系人，避免部分唯一索引冲突。

### 2.4 表：`base.category`

采购类别，按组织归属；编码在组织内唯一且稳定。

| 列 | 类型 | 可空 | 默认 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | `uuid` | 否 | 应用生成 | 主键 |
| `org_id` | `uuid` | 否 | — | FK → `iam.organization(id)` |
| `code` | `varchar(64)` | 否 | — | 类别编码；创建后不可改 |
| `name` | `varchar(200)` | 否 | — | 类别名称 |
| `goods_or_service` | `varchar(16)` | 否 | — | `GOODS` / `SERVICE` |
| `status` | `varchar(32)` | 否 | `ACTIVE` | `ACTIVE` / `INACTIVE` |
| `version` | `integer` | 否 | `1` | 乐观锁 |
| `created_at` | `timestamptz` | 否 | `now()` | 创建时间 |
| `updated_at` | `timestamptz` | 否 | `now()` | 更新时间 |
| `created_by` | `uuid` | 是 | `NULL` | 创建人 |
| `updated_by` | `uuid` | 是 | `NULL` | 更新人 |

约束与索引：

| 名称 | 类型 | 定义 |
| --- | --- | --- |
| `pk_category` | 主键 | `(id)` |
| `fk_category_org` | FK | `org_id → iam.organization(id) ON DELETE RESTRICT` |
| `uq_category_org_code` | 唯一 | `(org_id, code)` |
| `ck_category_goods_or_service` | CHECK | `goods_or_service IN ('GOODS','SERVICE')` |
| `ck_category_status` | CHECK | `status IN ('ACTIVE','INACTIVE')` |
| `ck_category_code_not_blank` | CHECK | `btrim(code) <> ''` |
| `ck_category_name_not_blank` | CHECK | `btrim(name) <> ''` |
| `ix_category_org_status_code` | 索引 | `(org_id, status, code)` |

### 2.5 表：`base.uom`

计量单位，全局共享；`precision` 表示数量小数位数。

| 列 | 类型 | 可空 | 默认 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | `uuid` | 否 | 应用生成 | 主键 |
| `code` | `varchar(32)` | 否 | — | 单位编码；全局唯一且创建后不可改 |
| `name` | `varchar(100)` | 否 | — | 单位名称 |
| `precision` | `smallint` | 否 | — | 数量小数位，`0..6` |
| `status` | `varchar(32)` | 否 | `ACTIVE` | `ACTIVE` / `INACTIVE` |
| `version` | `integer` | 否 | `1` | 乐观锁 |
| `created_at` | `timestamptz` | 否 | `now()` | 创建时间 |
| `updated_at` | `timestamptz` | 否 | `now()` | 更新时间 |
| `created_by` | `uuid` | 是 | `NULL` | 创建人 |
| `updated_by` | `uuid` | 是 | `NULL` | 更新人 |

约束与索引：

| 名称 | 类型 | 定义 |
| --- | --- | --- |
| `pk_uom` | 主键 | `(id)` |
| `uq_uom_code` | 唯一 | `(code)` |
| `ck_uom_precision` | CHECK | `precision BETWEEN 0 AND 6` |
| `ck_uom_status` | CHECK | `status IN ('ACTIVE','INACTIVE')` |
| `ck_uom_code_not_blank` | CHECK | `btrim(code) <> ''` |
| `ix_uom_status_code` | 索引 | `(status, code)` |

### 2.6 表：`base.currency`

ISO 4217 币种，全局共享。

| 列 | 类型 | 可空 | 默认 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | `uuid` | 否 | 应用生成 | 主键 |
| `code` | `char(3)` | 否 | — | ISO 4217 三位大写代码；唯一且创建后不可改 |
| `name` | `varchar(100)` | 否 | — | 币种名称 |
| `minor_unit` | `smallint` | 否 | — | 金额小数位，`0..4` |
| `status` | `varchar(32)` | 否 | `ACTIVE` | `ACTIVE` / `INACTIVE` |
| `version` | `integer` | 否 | `1` | 乐观锁 |
| `created_at` | `timestamptz` | 否 | `now()` | 创建时间 |
| `updated_at` | `timestamptz` | 否 | `now()` | 更新时间 |
| `created_by` | `uuid` | 是 | `NULL` | 创建人 |
| `updated_by` | `uuid` | 是 | `NULL` | 更新人 |

约束与索引：

| 名称 | 类型 | 定义 |
| --- | --- | --- |
| `pk_currency` | 主键 | `(id)` |
| `uq_currency_code` | 唯一 | `(code)` |
| `ck_currency_code_iso4217` | CHECK | `code ~ '^[A-Z]{3}$'` |
| `ck_currency_minor_unit` | CHECK | `minor_unit BETWEEN 0 AND 4` |
| `ck_currency_status` | CHECK | `status IN ('ACTIVE','INACTIVE')` |
| `ix_currency_status_code` | 索引 | `(status, code)` |

### 2.7 表：`base.fx_rate_reference`

手工汇率依据，全局共享；本期只登记文字来源，不接入附件平台。

| 列 | 类型 | 可空 | 默认 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | `uuid` | 否 | 应用生成 | 主键 |
| `base_currency` | `char(3)` | 否 | — | 基准币种；FK → `base.currency(code)` |
| `quote_currency` | `char(3)` | 否 | — | 报价币种；FK → `base.currency(code)` |
| `rate` | `numeric(20,10)` | 否 | — | 1 单位报价币种折算的基准币种数量；必须 > 0 |
| `rate_date` | `date` | 否 | — | 汇率日期 |
| `source` | `varchar(500)` | 否 | — | 文字来源/依据；必填 |
| `source_digest` | `char(64)` | 否 | — | `sha256(btrim(source))` 十六进制；用于唯一键，避免长文本索引 |
| `attachment_id` | `uuid` | 是 | `NULL` | SPEC-04 预留；本期无外键、不暴露写入 |
| `version` | `integer` | 否 | `1` | 行版本 |
| `created_at` | `timestamptz` | 否 | `now()` | 创建时间 |
| `updated_at` | `timestamptz` | 否 | `now()` | 更新时间 |
| `created_by` | `uuid` | 是 | `NULL` | 登记人 |
| `updated_by` | `uuid` | 是 | `NULL` | 更新人（本期无更新） |

约束与索引：

| 名称 | 类型 | 定义 |
| --- | --- | --- |
| `pk_fx_rate_reference` | 主键 | `(id)` |
| `fk_fx_rate_base_currency` | FK | `base_currency → base.currency(code) ON DELETE RESTRICT` |
| `fk_fx_rate_quote_currency` | FK | `quote_currency → base.currency(code) ON DELETE RESTRICT` |
| `ck_fx_rate_positive` | CHECK | `rate > 0` |
| `ck_fx_rate_pair_distinct` | CHECK | `base_currency <> quote_currency` |
| `ck_fx_rate_source_not_blank` | CHECK | `btrim(source) <> ''` |
| `uq_fx_rate_pair_date_source` | 唯一 | `(base_currency, quote_currency, rate_date, source_digest)` |
| `ix_fx_rate_pair_date` | 索引 | `(base_currency, quote_currency, rate_date DESC)` |

说明：同一币种对、同一日期、同一来源文本只允许一条记录；更正汇率需更换来源文本或汇率日期，或由后续 Spec 引入版本化汇率。`attachment_id` 仅建列留位，API 不接受写入，响应固定返回 `null`。

### 2.8 表：`base.delivery_location`

交付地点，按组织归属；编码在组织内唯一且稳定。

| 列 | 类型 | 可空 | 默认 | 说明 |
| --- | --- | --- | --- | --- |
| `id` | `uuid` | 否 | 应用生成 | 主键 |
| `org_id` | `uuid` | 否 | — | FK → `iam.organization(id)` |
| `code` | `varchar(64)` | 否 | — | 地点编码；创建后不可改 |
| `name` | `varchar(200)` | 否 | — | 地点名称 |
| `address` | `varchar(500)` | 否 | — | 地址 |
| `status` | `varchar(32)` | 否 | `ACTIVE` | `ACTIVE` / `INACTIVE` |
| `version` | `integer` | 否 | `1` | 乐观锁 |
| `created_at` | `timestamptz` | 否 | `now()` | 创建时间 |
| `updated_at` | `timestamptz` | 否 | `now()` | 更新时间 |
| `created_by` | `uuid` | 是 | `NULL` | 创建人 |
| `updated_by` | `uuid` | 是 | `NULL` | 更新人 |

约束与索引：

| 名称 | 类型 | 定义 |
| --- | --- | --- |
| `pk_delivery_location` | 主键 | `(id)` |
| `fk_delivery_location_org` | FK | `org_id → iam.organization(id) ON DELETE RESTRICT` |
| `uq_delivery_location_org_code` | 唯一 | `(org_id, code)` |
| `ck_delivery_location_status` | CHECK | `status IN ('ACTIVE','INACTIVE')` |
| `ck_delivery_location_code_not_blank` | CHECK | `btrim(code) <> ''` |
| `ck_delivery_location_name_not_blank` | CHECK | `btrim(name) <> ''` |
| `ck_delivery_location_address_not_blank` | CHECK | `btrim(address) <> ''` |
| `ix_delivery_location_org_status_code` | 索引 | `(org_id, status, code)` |

### 2.9 ORM 与值对象边界

- `models.py` 只映射 `base` 表；不反向依赖 API、FastAPI 或前端类型。
- `values.py` 定义 `SupplierStatus`、`BaseDataStatus`、`GoodsOrService`，并提供：
  - `SupplierStatus.can_invite()`：仅 `ACTIVE` 为真；
  - `SupplierStatus.can_award()`：仅 `ACTIVE` 为真；
  - `normalize_contact_match_key(name, email)`；
  - `parse_decimal_string()` / `format_rate()`：拒绝指数、NaN、超精度，内部用 `decimal.Decimal`。
- 下游 Spec 通过 `supplier_id`、`category_id`、`uom.code`、`currency.code`、`delivery_location_id` 引用；本 Spec 不注册 `CATEGORY` 数据范围谓词。

## 3. API 设计

### 3.1 通用协议

沿用现有 `/api/v1`、camelCase、problem+json、`X-Trace-Id` 约定。

| 项目 | 约定 |
| --- | --- |
| 认证 | `Authorization: Bearer <token>`；由现有 `get_current_principal` 解析 |
| 列表 | `page` 从 0 开始，默认 0；`size` 默认 20，最大 100；返回 `{data, page}` |
| 排序 | `sort=field,asc|desc`；只接受白名单字段；非法排序 422 `VALIDATION_FAILED` |
| 单资源 | 返回资源对象；`ETag: "<version>"` |
| 写操作 | `POST` 创建；`PUT` 整体编辑；状态动作用 `/actions/{action}`；不提供 `DELETE` |
| 乐观锁 | `PUT` 和状态动作必须带 `If-Match: "<version>"`；缺失 428 `PRECONDITION_REQUIRED`；不匹配 409 `VERSION_CONFLICT` |
| 十进制 | 汇率等数值均为 JSON 字符串；响应不输出 JSON number |
| 错误 | `application/problem+json`，含 `code`、`title`、`status`、`detail`、`traceId`、`fieldErrors`、`details` |

通用错误码：

| HTTP | code | 场景 |
| --- | --- | --- |
| 400 | `MALFORMED_REQUEST` | JSON、日期、十进制字符串格式错误 |
| 401 | `UNAUTHENTICATED` | 无有效身份令牌（现有认证依赖） |
| 403 | `ACCESS_DENIED` | 缺少动作权限 |
| 403 | `DATA_SCOPE_DENIED` | 显式组织参数越权或创建目标组织越权 |
| 404 | `RESOURCE_NOT_FOUND` | 对象不存在或不可感知（含对象级越权） |
| 409 | `VERSION_CONFLICT` | `If-Match` 版本不匹配 |
| 409 | `DUPLICATE_CODE` | 类别/单位/币种/地点编码重复 |
| 409 | `DUPLICATE_RATE_REFERENCE` | 同币种对、日期、来源的汇率已存在 |
| 422 | `VALIDATION_FAILED` | 字段/业务规则校验失败；导入含逐行错误 |
| 428 | `PRECONDITION_REQUIRED` | 修改请求缺少 `If-Match` |
| 500 | `INTERNAL_ERROR` | 未预期错误 |

### 3.2 供应商查询

#### `GET /api/v1/suppliers`

- 权限：`supplier:read`。
- 数据范围：全局共享（Q2），不按组织过滤。
- 查询参数：

| 参数 | 类型 | 必填 | 默认 | 说明 |
| --- | --- | --- | --- | --- |
| `page` | integer ≥ 0 | 否 | `0` | 页码 |
| `size` | integer 1..100 | 否 | `20` | 每页 |
| `keyword` | string 1..100 | 否 | — | 不区分大小写包含匹配 `name/code/externalId/unifiedCreditCode` |
| `status` | enum | 否 | — | `ACTIVE` / `INACTIVE` / `BLACKLISTED`；缺省返回全部状态 |
| `sort` | string | 否 | `name,asc` | 白名单：`name/code/externalId/status/syncedAt/updatedAt` |

- 拒绝范围参数：请求出现 `orgId` 或 `deptId` 时返回 403 `DATA_SCOPE_DENIED`，并写安全审计（AC-07）。
- 响应 200：

```json
{
  "data": [
    {
      "id": "0193...",
      "externalId": "EXT-0001",
      "code": "SUP-0001",
      "name": "示例供应商",
      "unifiedCreditCode": "91310000XXXXXXXXXX",
      "status": "INACTIVE",
      "syncedAt": "2026-12-12T10:30:00+08:00",
      "updatedAt": "2026-12-12T10:30:05+08:00",
      "version": 3
    }
  ],
  "page": { "number": 0, "size": 20, "totalElements": 1, "totalPages": 1 }
}
```

- 列表不返回联系人，避免大列表膨胀；详情单独读取。

#### `GET /api/v1/suppliers/{id}`

- 权限：`supplier:read`；供应商全局，无对象级组织检查。
- 响应 200：供应商摘要字段 + 当前联系人：

```json
{
  "id": "0193...",
  "externalId": "EXT-0001",
  "code": "SUP-0001",
  "name": "示例供应商",
  "unifiedCreditCode": "91310000XXXXXXXXXX",
  "status": "BLACKLISTED",
  "syncedAt": "2026-12-12T10:30:00+08:00",
  "version": 4,
  "contacts": [
    {
      "id": "0194...",
      "name": "张三",
      "email": "zhang@example.com",
      "phone": "13800000000",
      "isPrimary": true
    }
  ],
  "createdAt": "2026-12-01T09:00:00+08:00",
  "updatedAt": "2026-12-12T10:30:05+08:00"
}
```

- 响应头：`ETag: "4"`。
- 不存在：404 `RESOURCE_NOT_FOUND`。

### 3.3 供应商导入

#### `POST /api/v1/suppliers/import`

- 权限：`supplier:import`。
- 幂等：不要求通用 `Idempotency-Key`（SPEC-05 负责）；按 `externalId` 安全重试。请求若携带 `Idempotency-Key` 也不参与本 Spec 的幂等判断。
- 请求体上限：1000 个供应商；每供应商最多 20 个联系人；HTTP body 上限 10 MB。
- 请求：

```json
{
  "syncedAt": "2026-12-12T10:30:00+08:00",
  "suppliers": [
    {
      "externalId": "EXT-0001",
      "code": "SUP-0001",
      "name": "示例供应商",
      "status": "ACTIVE",
      "unifiedCreditCode": "91310000XXXXXXXXXX",
      "contacts": [
        {
          "name": "张三",
          "email": "zhang@example.com",
          "phone": "13800000000",
          "isPrimary": true
        }
      ]
    }
  ]
}
```

字段校验：

| 字段 | 规则 |
| --- | --- |
| `syncedAt` | 必填，ISO 8601 带时区；作为本批快照时间 |
| `suppliers` | 必填，1..1000 条 |
| `externalId` | 必填，去空格后 1..128 |
| `code` | 必填，去空格后 1..64 |
| `name` | 必填，去空格后 1..200 |
| `status` | 必填，`ACTIVE` / `INACTIVE` / `BLACKLISTED` |
| `unifiedCreditCode` | 可选，≤64 |
| `contacts` | 可选，≤20 |
| `contacts[].name` | 必填，去空格后 1..200 |
| `contacts[].email` | 可选，≤320，标准邮箱格式 |
| `contacts[].phone` | 可选，≤50，只允许数字、空格、`+`、`-`、`(`、`)` |
| `contacts[].isPrimary` | 可选，默认 `false` |

结构校验（任一失败 → 422，零写入）：

1. 供应商数组为空或超过 1000。
2. 同一批次内 `externalId` 重复。
3. 同一供应商内联系人 `match_key` 重复。
4. 同一供应商内多于一个 `isPrimary=true`。
5. 任意必填字段缺失/空白/超长、状态非法、邮箱/电话格式非法。

422 响应：

```json
{
  "type": "https://purchase.example/problems/validation-failed",
  "title": "请求参数校验失败",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "供应商导入存在结构性错误，整批未写入。",
  "traceId": "b8a5...",
  "fieldErrors": [
    {
      "field": "suppliers[2].externalId",
      "message": "externalId 不能为空",
      "code": "REQUIRED"
    },
    {
      "field": "suppliers[5].status",
      "message": "status 必须是 ACTIVE、INACTIVE 或 BLACKLISTED",
      "code": "INVALID_ENUM"
    }
  ],
  "details": {
    "invalidRows": [
      {
        "index": 2,
        "externalId": null,
        "errors": [
          { "field": "externalId", "code": "REQUIRED", "message": "externalId 不能为空" }
        ]
      },
      {
        "index": 5,
        "externalId": "EXT-0006",
        "errors": [
          {
            "field": "status",
            "code": "INVALID_ENUM",
            "message": "status 必须是 ACTIVE、INACTIVE 或 BLACKLISTED"
          }
        ]
      }
    ]
  }
}
```

- 422 时数据库不得存在本批任何供应商或联系人（AC-03）；校验在写事务之前完成。
- 成功 200：

```json
{
  "batchId": "0195...",
  "imported": 1,
  "updated": 2,
  "skippedStale": 0,
  "warnings": [
    "第 3 行（EXT-0003）：供应商无联系人",
    "第 4 行（EXT-0004）：供应商无主联系人"
  ]
}
```

计数语义：

| 字段 | 含义 |
| --- | --- |
| `imported` | 本次新建的供应商数 |
| `updated` | 已存在且 `syncedAt >= 库存 synced_at` 的供应商数（含内容相同但刷新同步时间） |
| `skippedStale` | 已存在但 `syncedAt < 库存 synced_at`，为避免旧快照覆盖新快照而跳过的供应商数 |
| `warnings` | 人类可读警告；不阻断导入 |
| `batchId` | 本次导入批次 ID，用于审计关联与问题定位 |

- 状态为 `INACTIVE` / `BLACKLISTED` 不阻断导入，也不删除记录；导入结果保留状态快照（AC-04）。
- 供应商状态业务约束由下游 Spec 执行：`INACTIVE` 不得用于新邀请，`BLACKLISTED` 不得邀请和授标；本 Spec 在 `values.py` 提供 `can_invite()` / `can_award()` 供下游复用。

### 3.4 基础数据查询与维护

统一入口 `/api/v1/base-data/{type}`，`type ∈ {categories, uoms, currencies, delivery-locations}`。

#### `GET /api/v1/base-data/{type}`

- 权限：`base_data:read`。
- 通用参数：

| 参数 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `page` / `size` | integer | `0` / `20` | 分页，size 最大 100 |
| `status` | enum | `ACTIVE` | `ACTIVE` / `INACTIVE` / `ALL`；默认只返回启用项，维护页显式传 `ALL` |
| `keyword` | string 1..100 | — | 匹配 `code` 或 `name` |
| `sort` | string | `code,asc` | 白名单：`code/name/status/updatedAt` |

- 类型专属参数：

| type | 额外参数 | 组织范围 |
| --- | --- | --- |
| `categories` | `goodsOrService=GOODS|SERVICE`；`orgId` 可选 | 只返回调用者授权组织内的类别 |
| `delivery-locations` | `orgId` 可选 | 只返回调用者授权组织内的地点 |
| `uoms` | — | 全局 |
| `currencies` | — | 全局 |

- 组织范围规则：
  - `ORG` 授权取 `principal.org_ids`；`DEPT` 授权通过 `iam.department` 解析其 `org_id` 后并入；
  - `ALL_AUDIT` 可读全部组织；
  - 无组织范围且非 `ALL_AUDIT` 时返回空列表（不报错）；
  - 显式 `orgId` 必须属于调用者授权组织，否则 403 `DATA_SCOPE_DENIED`；不得通过参数扩大范围（AC-07）。
  - 对 `uoms` / `currencies` 传 `orgId` 返回 422 `VALIDATION_FAILED`（该类型不支持组织范围）。
- 响应 200：

```json
{
  "data": [
    {
      "id": "0196...",
      "orgId": "0190...",
      "orgCode": "ORG-HQ",
      "orgName": "总部",
      "code": "IT-HARDWARE",
      "name": "IT 硬件",
      "goodsOrService": "GOODS",
      "status": "ACTIVE",
      "version": 1,
      "createdAt": "2026-12-12T09:00:00+08:00",
      "updatedAt": "2026-12-12T09:00:00+08:00"
    }
  ],
  "page": { "number": 0, "size": 20, "totalElements": 1, "totalPages": 1 }
}
```

各类型资源字段：

| type | 资源字段 |
| --- | --- |
| `categories` | `id/orgId/orgCode/orgName/code/name/goodsOrService/status/version/createdAt/updatedAt` |
| `uoms` | `id/code/name/precision/status/version/createdAt/updatedAt` |
| `currencies` | `id/code/name/minorUnit/status/version/createdAt/updatedAt` |
| `delivery-locations` | `id/orgId/orgCode/orgName/code/name/address/status/version/createdAt/updatedAt` |

#### `GET /api/v1/base-data/{type}/{id}`

- 权限：`base_data:read`。
- 组织归属类型：对象 `orgId` 不在授权组织内 → 404 `RESOURCE_NOT_FOUND`（不泄露存在性）；全局类型直接返回。
- 响应 200：对应类型资源对象；`ETag: "<version>"`。

#### `POST /api/v1/base-data/{type}`

- 权限：`base_data:manage`。
- 请求字段：

| type | 必填 | 可选 |
| --- | --- | --- |
| `categories` | `orgId`、`code`、`name`、`goodsOrService` | — |
| `uoms` | `code`、`name`、`precision` | — |
| `currencies` | `code`、`name`、`minorUnit` | — |
| `delivery-locations` | `orgId`、`code`、`name`、`address` | — |

- 校验：
  - `code` 去空格后非空；类别/地点 ≤64，单位 ≤32；币种必须匹配 `^[A-Z]{3}$`。
  - 名称：类别/地点 ≤200，单位/币种 ≤100；去空格后非空。
  - `precision` 0..6；`minorUnit` 0..4；均为整数，不接受小数。
  - 类别/地点 `orgId` 必须在调用者授权组织内，否则 403 `DATA_SCOPE_DENIED`。
  - 编码在约定范围内已存在 → 409 `DUPLICATE_CODE`，`details` 返回 `type`、`code`、`orgId`。
- 成功 201，响应资源对象，`Location: /api/v1/base-data/{type}/{id}`，`ETag: "1"`。

#### `PUT /api/v1/base-data/{type}/{id}`

- 权限：`base_data:manage`；组织归属类型需对象在授权组织内，否则 404。
- 必须带 `If-Match: "<version>"`；缺失 428，不匹配 409。
- 可改字段：

| type | 可改字段 | 不可改字段 |
| --- | --- | --- |
| `categories` | `name`、`goodsOrService` | `id`、`orgId`、`code`、`status` |
| `uoms` | `name`、`precision` | `id`、`code`、`status` |
| `currencies` | `name`、`minorUnit` | `id`、`code`、`status` |
| `delivery-locations` | `name`、`address` | `id`、`orgId`、`code`、`status` |

- 编码与组织创建后不可改，保证后续单据引用稳定（BR-04）。
- 成功 200，`version + 1`，返回新 `ETag`。
- 409 响应包含 `details.currentVersion` 与 `details.current` 资源摘要；客户端必须刷新后重试，不接受强制覆盖参数。

#### `POST /api/v1/base-data/{type}/{id}/actions/{action}`

- `action ∈ {activate, deactivate}`；权限 `base_data:manage`；组织归属检查同上。
- 必须带 `If-Match`。
- 已是目标状态时幂等成功 200（版本仍 +1，便于审计和并发收敛）；不返回 409。
- 停用不删除记录；历史引用保留（AC-05）。
- 成功 200，返回资源对象与新 `ETag`。

### 3.5 手工汇率

#### `GET /api/v1/fx-rates`

- 权限：`fx_rate:read`；全局，无组织范围。
- 参数：

| 参数 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `page` / `size` | integer | `0` / `20` | 分页，size 最大 100 |
| `baseCurrency` | string(3) | — | 基准币种 |
| `quoteCurrency` | string(3) | — | 报价币种 |
| `rateDateFrom` / `rateDateTo` | date | — | 汇率日期闭区间 |
| `sort` | string | `rateDate,desc` | 白名单：`rateDate/createdAt/baseCurrency/quoteCurrency` |

- 响应 200：

```json
{
  "data": [
    {
      "id": "0197...",
      "baseCurrency": "CNY",
      "quoteCurrency": "USD",
      "rate": "7.1234000000",
      "rateDate": "2026-12-10",
      "source": "中国外汇交易中心 2026-12-10 中间价",
      "attachmentId": null,
      "version": 1,
      "createdAt": "2026-12-12T10:00:00+08:00"
    }
  ],
  "page": { "number": 0, "size": 20, "totalElements": 1, "totalPages": 1 }
}
```

#### `GET /api/v1/fx-rates/{id}`

- 权限：`fx_rate:read`；404 处理同通用规则；响应资源对象 + `ETag`。

#### `POST /api/v1/fx-rates`

- 权限：`fx_rate:register`（US-07 采购员登记；Q3 的基础数据维护写权限不覆盖本操作）。
- 请求：

```json
{
  "baseCurrency": "CNY",
  "quoteCurrency": "USD",
  "rate": "7.1234000000",
  "rateDate": "2026-12-10",
  "source": "中国外汇交易中心 2026-12-10 中间价"
}
```

- 校验：
  - 币种必须是已存在且 `ACTIVE` 的 `base.currency`；否则 422 `VALIDATION_FAILED`，`fieldErrors` 指向 `baseCurrency`/`quoteCurrency`。
  - `baseCurrency != quoteCurrency`；否则 422。
  - `rate` 必须是十进制字符串，正数，整数位 ≤10、小数位 ≤10；拒绝 `1e-3`、`NaN`、`Infinity`、负数和零。超过 10 位小数不做四舍五入，直接 422（避免静默改变数值）。
  - `rateDate` 必须是 `YYYY-MM-DD`。
  - `source` 去空格后 1..500 字符。
  - 本期不接受 `attachmentId`；请求出现该字段返回 422 `VALIDATION_FAILED`（`code=ATTACHMENT_NOT_SUPPORTED`），为 SPEC-04 预留。
- 重复唯一键 → 409 `DUPLICATE_RATE_REFERENCE`，`details.existingId` 返回已存在记录。
- 成功 201，返回资源对象；`rate` 统一格式化为 10 位小数（如输入 `"7.1234"` 返回 `"7.1234000000"`，数值在约定精度内一致）；`attachmentId` 固定 `null`。
- 本期不提供更新/删除；更正通过新来源/新日期登记，或在后续 Spec 引入版本化汇率。

### 3.6 权限依赖与拒绝行为

- 每个路由使用独立依赖检查权限：`require_supplier_read`、`require_supplier_import`、`require_base_data_read`、`require_base_data_manage`、`require_fx_rate_read`、`require_fx_rate_register`。
- 权限缺失：403 `ACCESS_DENIED`，写安全审计（`AUTHZ_ACTION_DENIED`，`MISSING_PERMISSION`）。
- 显式范围参数越权：403 `DATA_SCOPE_DENIED`，写安全审计（`AUTHZ_SCOPE_DENIED`，`CLIENT_SCOPE_OVERRIDE`）。
- 对象级越权：404 `RESOURCE_NOT_FOUND`；仅“对象存在但越权”写安全审计（`OUT_OF_SCOPE`），不存在保持静默，避免枚举。
- 拒绝响应不包含角色名、组织全量、联系人信息或令牌内容。

## 4. 权限与数据范围

### 4.1 权限编码

全部遵循 `<resource>:<action>`，由 `platform/base/permissions.py` 在导入时调用 `register_permission(..., owner_spec="SPEC-03", ...)` 注册。

| 权限 | 说明 |
| --- | --- |
| `supplier:read` | 读取供应商名单与详情 |
| `supplier:import` | 导入供应商名单快照 |
| `base_data:read` | 读取类别、单位、币种、交付地点 |
| `base_data:manage` | 维护类别、单位、币种、交付地点（创建、编辑、启用/停用） |
| `fx_rate:read` | 查询手工汇率依据 |
| `fx_rate:register` | 登记手工汇率依据 |

### 4.2 角色基线授权

| 权限 | APPLICANT | BUYER | PURCHASE_MANAGER | RECEIVER | FINANCE_CLERK | AUDITOR | ADMIN | INTEGRATION |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `supplier:read` | — | 是 | 是 | — | — | 是 | — | — |
| `supplier:import` | — | 是 | — | — | — | — | — | 是 |
| `base_data:read` | — | 是 | 是 | — | — | 是 | 是 | — |
| `base_data:manage` | — | — | — | — | — | — | 是 | — |
| `fx_rate:read` | — | 是 | 是 | — | — | 是 | — | — |
| `fx_rate:register` | — | 是 | — | — | — | — | — | — |

说明：

- Q3 的“基础数据维护写操作仅系统管理员”按需求 US-04/05/06/08 解释为类别、单位、币种、交付地点；汇率登记按 US-07 由采购员执行，不属于 Q3 的基础数据维护写操作。
- `ADMIN` 默认只获得平台配置能力，不自动获得供应商读取；如需读取供应商，必须通过角色配置显式授予，符合技术基线 §7.2。
- `INTEGRATION` 仅获得供应商导入，用于服务账号；不获得页面读取或其他写权限。
- 角色授权通过 IAM bootstrap 写入 `iam.role_permission`，不硬编码角色名称到业务代码。

### 4.3 注册与 bootstrap 扩展机制

现有 `iam/permissions.py` 的 `BASELINE_ROLE_PERMISSIONS` 是 SPEC-02 的不可变基线。本 Spec 增加：

1. `iam/permissions.py` 新增 `register_role_permissions(role_code, codes)` 和内部扩展映射；`baseline_role_permissions()` 返回“SPEC-02 基线 + 已注册扩展”的合并结果。
2. `platform/base/permissions.py` 注册 6 个权限，并调用 `register_role_permissions` 追加 §4.2 的授权。
3. `caigou/platform/base/__init__.py` 导入 `permissions`；`caigou.main` 与 `caigou.cli.bootstrap_iam` 显式导入 `caigou.platform.base`，保证注册顺序稳定。
4. `bootstrap_iam` 仍使用 `ensure_registered_permissions` 校验合并后的全部编码；重复或非法编码在启动/引导阶段失败。
5. 单元测试覆盖：重复注册报错、非法编码报错、合并后的角色授权符合 §4.2、未注册编码被拒绝。

### 4.4 数据范围

| 数据 | 范围规则 |
| --- | --- |
| 供应商 | 全局共享（Q2）；`supplier:read` 可读全部，`supplier:import` 可写全部；不接受 `orgId/deptId` 参数 |
| 类别 | 按 `org_id`；读取限授权组织，维护限授权组织 |
| 交付地点 | 按 `org_id`；规则同类别 |
| 计量单位 | 全局引用数据；`base_data:read` 可读，`base_data:manage` 可写 |
| 币种 | 全局引用数据；规则同计量单位 |
| 汇率依据 | 全局引用数据；`fx_rate:read` 可读，`fx_rate:register` 可写 |

组织范围计算：

```text
authorized_org_ids =
    principal.org_ids                                # ORG 授权
  ∪ { department.org_id | department.id ∈ principal.dept_ids }  # DEPT 授权
```

- `ALL_AUDIT`：读取全部组织，但 `allows_write=false`；审计角色不获得 `base_data:manage`，因此不能写。
- 无组织范围且非 `ALL_AUDIT`：读取返回空列表；创建/修改一律拒绝。
- 列表查询在 SQL 层拼接组织谓词；详情/写操作执行对象级检查；禁止“先查出再在页面判断”。
- 客户端传入的 `orgId` 只能收窄到授权组织子集，不能扩大；未授权 `orgId` 返回 403 `DATA_SCOPE_DENIED`。

## 5. 事务、幂等与审计

### 5.1 供应商导入事务

```text
认证 + 权限检查
→ 读取并解析请求（Pydantic 形状校验）
→ 结构校验（纯内存，收集全部行错误）
   ├─ 有错误：返回 422，不开启写事务，零写入
   └─ 无错误：进入事务
→ 按 externalId 升序排序
→ SELECT ... WHERE external_id = ANY(:ids) ORDER BY external_id FOR UPDATE
→ 新建 / 更新 / 陈旧跳过
→ 按 match_key 升序同步联系人
→ 写业务审计（同一事务）
→ commit
→ 返回计数、batchId、warnings
```

关键规则：

- **整批回滚**：任何数据库错误（唯一键、CHECK、FK、审计写入）导致事务回滚，不留下半批供应商或联系人（AC-03）。
- **按 `externalId` 安全重试**：唯一约束 `uq_supplier_external_id` 是最终保证；重复提交同一批次只更新，不新增（AC-02、AC-09）。
- **并发同 `externalId`**：
  - 事务内按 `external_id` 升序加 `FOR UPDATE`；新建使用 `INSERT ... ON CONFLICT (external_id) DO NOTHING`；
  - 若并发事务先插入，当前事务的 `DO NOTHING` 返回空，随后按 `external_id` 重新读取并转为更新；
  - 联系人按 `(supplier_id, match_key)` 唯一键 upsert；主联系人先清后设；
  - 确定性排序避免两个批次以不同顺序锁行造成死锁。
- **陈旧快照**：若 `incoming.syncedAt < supplier.synced_at`，跳过该供应商及联系人，计入 `skippedStale` 并产生警告；避免旧批次覆盖新快照。相等则应用并刷新同步时间。
- **计数**：`imported` 只统计本次真正插入的行；`updated` 统计已存在且未被陈旧跳过的行；并发冲突后转为更新的行计入 `updated`。
- **联系人缺失**：不物理删除；不在新快照中的联系人置 `is_current=false`；再次出现时恢复。
- **无通用幂等表**：不创建 `ops.idempotency_key` 记录；通用幂等由 SPEC-05 负责。本 Spec 的“重复提交相同批次不新增记录”由 `externalId` upsert 保证。

### 5.2 基础数据写入事务

- 创建：单事务插入资源 + 审计；唯一键冲突返回 409，事务回滚。
- 编辑/状态动作：
  ```text
  权限检查 → 读取资源（组织范围检查）→ 校验 If-Match
  → 更新字段/状态 → version = version + 1 → 写审计 → commit
  ```
- 版本不匹配：409 `VERSION_CONFLICT`，不写审计业务变更（可记录安全审计或结构化日志，按现有模式），返回 `currentVersion` 与当前摘要。
- 状态动作幂等：已是目标状态仍成功并 `version + 1`，保证并发调用可收敛。

### 5.3 汇率登记事务

- 单事务插入 `base.fx_rate_reference` + 审计；唯一键冲突返回 409 `DUPLICATE_RATE_REFERENCE`。
- 不更新既有汇率；本期不提供版本化。
- `rate` 以 `Decimal` 从字符串解析，不使用 `float`；写入 `numeric(20,10)`。

### 5.4 审计

使用现有 `audit.audit_event`（追加写，不更新/删除）。

业务审计（与业务事务同事务）：

| aggregate_type | action | 触发 | after_json 最小内容 |
| --- | --- | --- | --- |
| `SUPPLIER_IMPORT` | `SUPPLIER_IMPORTED` | 导入成功 | `batchId`、`imported`、`updated`、`skippedStale`、`supplierCount`、`syncedAt`、`externalIdsSha256` |
| `SUPPLIER` | `SUPPLIER_CREATED` | 新建供应商 | `externalId`、`code`、`name`、`status` |
| `SUPPLIER` | `SUPPLIER_UPDATED` | 内容变化 | `changedFields`、`before`/`after` 仅含 `code/name/status/unifiedCreditCode` |
| `SUPPLIER` | `SUPPLIER_STATUS_CHANGED` | 状态变化 | `beforeStatus`、`afterStatus`、`syncedAt` |
| `CATEGORY` / `UOM` / `CURRENCY` / `DELIVERY_LOCATION` | `BASE_DATA_CREATED` | 创建 | `code`、`name`、`orgId`、`status`、类型特有字段 |
| 同上 | `BASE_DATA_UPDATED` | 编辑 | `changedFields`、`before`/`after` 最小字段 |
| 同上 | `BASE_DATA_STATUS_CHANGED` | 启用/停用 | `beforeStatus`、`afterStatus` |
| `FX_RATE_REFERENCE` | `FX_RATE_REGISTERED` | 登记汇率 | 币种对、`rate`（字符串）、`rateDate`、`source` |

审计约束：

- 记录 `trace_id`、`actor_id`、`aggregate_type`、`aggregate_id`、`occurred_at`、`ip_address`。
- 不记录完整令牌、密码、联系人邮箱/电话；联系人变化只记录计数或匹配键摘要。
- 业务审计与业务写入同事务：审计失败则整体回滚，返回 500 `INTERNAL_ERROR`。
- 拒绝访问使用现有 `DatabaseSecurityAuditSink` 独立短事务，失败只写结构化错误日志，不改变拒绝响应；`build_security_audit_event` 增加可选 `aggregate_type` 参数，以区分 `SUPPLIER`、`BASE_DATA`、`FX_RATE_REFERENCE`。

## 6. 前端设计

### 6.1 路由与导航

| 路由 | 页面 | 访问动作 |
| --- | --- | --- |
| `/base/suppliers` | 供应商列表 | `supplier:read` |
| `/base/suppliers/import` | 供应商导入 | `supplier:import` |
| `/base/data/categories` | 采购类别 | `base_data:read` |
| `/base/data/uoms` | 计量单位 | `base_data:read` |
| `/base/data/currencies` | 币种 | `base_data:read` |
| `/base/data/delivery-locations` | 交付地点 | `base_data:read` |
| `/base/fx-rates` | 手工汇率依据 | `fx_rate:read` |

- `navigationItems` 增加 `requiredAction` 字段；`AppLayout` 用 `allowedActions` 过滤菜单，不根据角色名推断。
- 新增 `RequireAction` 路由守卫：缺少动作时渲染 `ForbiddenPage`（文字说明“无权访问”，不发起数据请求）；服务端仍是最终安全边界，页面隐藏不是控制。
- 页面内写按钮同样用 `ActionButton action="..."` 控制；隐藏按钮不能替代服务端 403。

### 6.2 供应商列表页

- 组件：`Table` + `Input.Search` + `Select`（状态）+ 分页/排序。
- 列：名称、编码、外部 ID、统一编码、状态、最近同步时间、更新时间、操作。
- 状态列必须输出文字，不能只用颜色/图标：
  - `ACTIVE` → “启用”；
  - `INACTIVE` → “停用（不得用于新邀请）”；
  - `BLACKLISTED` → “黑名单（不得邀请和授标）”。
- 状态风险使用 `Tag` + 文案 + `Alert`/`Tooltip` 说明来源为导入快照和 `syncedAt`。
- “导入供应商”按钮仅在 `supplier:import` 时显示，点击进入 `/base/suppliers/import`。
- 详情抽屉：联系人列表、主联系人、状态风险说明；不展示账号/密码字段（本系统没有）。
- 查询参数只使用 `page/size/keyword/status/sort`；不传 `orgId/deptId`。

### 6.3 供应商导入页

- 输入方式：文件选择（仅 `.json`，≤10 MB）+ 可选粘贴 JSON；不实现 CSV 适配器（Q6）。
- 客户端只做 UX 级检查（可解析、有 `syncedAt`、`suppliers` 非空），最终校验以服务端为准。
- 提交 `POST /suppliers/import`；成功展示 `batchId`、`imported/updated/skippedStale` 和警告列表，并刷新供应商列表。
- 422 展示：
  - `ProblemAlert` 显示标题、`detail`、`traceId`；
  - 逐行错误表：行号、`externalId`、字段、原因；
  - 明确提示“整批未写入，请修正后重新导入”，不显示部分成功。
- 409/403/428 等按通用 problem 展示；不自动重试写请求。

### 6.4 基础数据页面

- 使用一个通用 `BaseDataPage`，按 `type` 配置列、表单字段和 API：
  - 类别：组织（只读展示）、编码、名称、货物/服务、状态、版本；
  - 单位：编码、名称、数量精度、状态；
  - 币种：编码、名称、小数位、状态；
  - 地点：组织、编码、名称、地址、状态。
- 查询默认 `status=ACTIVE`；“显示停用项”开关切换为 `status=ALL`，用于识别停用数据。
- “新增/编辑/停用/启用”仅在 `base_data:manage` 时显示。
- 表单：
  - 编码创建后只读；组织创建后只读；
  - `precision`、`minorUnit` 使用整数输入，范围分别 0..6、0..4；
  - 提交携带 `If-Match: "<version>"`（编辑/状态动作）；
  - 409 `VERSION_CONFLICT` 显示“数据已被他人修改，请刷新后重试”并重新拉取详情，不静默覆盖；
  - 409 `DUPLICATE_CODE` 在编码字段展示错误。
- 列表仅展示服务端返回的授权组织数据；不提供跨组织下拉扩大范围。新增时的组织选项来自 `/me.organizations`，服务端再次校验。

### 6.5 汇率页面

- 列表列：基准币种、报价币种、汇率（字符串原样展示）、汇率日期、来源、登记时间。
- 登记表单：
  - 币种下拉来自 `/base-data/currencies?status=ACTIVE`；
  - 汇率使用 `Input`（字符串）+ 正则 `^\d{1,10}(\.\d{1,10})?$`，禁止 `InputNumber`/`parseFloat`；
  - 日期 `DatePicker` 输出 `YYYY-MM-DD` 字符串；
  - 来源 `Input.TextArea`，1..500 字符；
  - 不展示附件上传（Q4）；`attachmentId` 固定为 `null`。
- 成功后刷新列表；`DUPLICATE_RATE_REFERENCE` 显示已存在记录提示；`VALIDATION_FAILED` 映射到字段。
- 前端类型中 `rate`、`precision`、`minorUnit` 均为 `string`/`number` 整数；任何金额/汇率不得经过 `Number()` 或浮点运算。

### 6.6 错误与权限展示

- 统一使用 `ProblemAlert`：显示 `title`、`detail`、`code`、`traceId`。
- 401：现有 `apiRequest` 清理会话并跳转登录。
- 403：页面级 `ForbiddenPage` 或 `ProblemAlert`；不显示写入口。
- 404：显示“资源不存在或无权访问”，不暴露对象是否存在。
- 422：表单字段错误 + 导入逐行错误；`traceId` 可复制。
- 409：版本冲突/编码重复/汇率重复分别给出可操作提示。

## 7. 测试策略

### 7.1 测试层次

| 层次 | 范围 | 工具/环境 |
| --- | --- | --- |
| 单元 | 值对象、状态枚举、权限注册、导入行校验、联系人匹配键、十进制解析、组织范围计算 | pytest |
| 集成 | 迁移升级/回退、唯一/CHECK/FK、导入首次/重复/并发/回滚、陈旧快照、联系人 current 标记、seed 双跑 | pytest + 真实 PostgreSQL（`CAIGOU_TEST_DATABASE_URL`，库名以 `_test` 结尾） |
| API | 列表/详情/导入/基础数据 CRUD/动作/汇率、分页排序、403/404/409/422/428、problem+json、ETag | httpx ASGITransport / FastAPI TestClient |
| 前端 | 页面渲染、动作门禁、状态文字、导入错误、十进制字符串、409 冲突、403 提示 | Vitest + Testing Library + MSW |
| 手工证据 | 真实 PostgreSQL 迁移/回退、seed 双跑、并发导入 SQL 断言、页面截图/操作记录 | QA 在 T03-06 执行 |

### 7.2 AC-01～AC-09 映射

| AC | 自动化测试 | 关键断言 | 手工证据 |
| --- | --- | --- | --- |
| AC-01 首次导入 | `tests/api/test_suppliers.py::test_import_first_time`；`tests/integration/test_supplier_import.py::test_first_import_persists_supplier_and_contacts` | 响应 `imported=1, updated=0`；按 `externalId` 可查；联系人/`syncedAt` 可查；前端 `SupplierImportPage` 成功态 | 真实库执行首次导入并查询 |
| AC-02 重复导入幂等 | `test_import_repeat_updates_snapshot`；集成 `test_repeat_import_keeps_single_supplier` | 供应商/联系人数量不增；快照更新、`syncedAt` 刷新；`imported=0, updated>=1`；前端刷新列表 | 重复导入同一 JSON |
| AC-03 结构错误整批回滚 | `test_import_structural_error_returns_422`；集成 `test_structural_error_writes_nothing`；单元 `test_import_validation_collects_all_rows` | 422 含行号/字段/原因；`supplier`/`supplier_contact` 计数不变；修正后可成功；前端错误表 | 真实库导入坏批次后 SQL 计数 |
| AC-04 停用/黑名单风险 | `test_list_supplier_statuses`、`test_supplier_detail_status`；集成 `test_reimport_keeps_status_snapshot`；前端 `SupplierListPage.test.tsx` | 记录不删除；API 返回 `INACTIVE/BLACKLISTED`；页面文字“停用/黑名单”；审计保留状态变更前后值 | 页面截图 + 审计查询 |
| AC-05 编码稳定与停用 | `test_base_data_crud_and_unique_codes`；集成 `test_category_location_unique_per_org`、`test_uom_currency_unique_code`；前端 `BaseDataPage.test.tsx` | `(orgId, code)`/`code` 唯一；停用可识别；`precision`/`minorUnit` 可读；默认 `status=ACTIVE` 不返回停用项 | 真实库唯一约束/停用查询 |
| AC-06 汇率精度 | `test_register_fx_rate_round_trip`；集成 `test_fx_rate_numeric_exact`；前端 `FxRatesPage.test.tsx` | 输入/返回在 10 位精度内一致；日期/来源原样；非正数/缺日期/缺来源 422；请求体为字符串 | 真实库查询 `rate::text` |
| AC-07 组织隔离与客户端不可扩大 | `test_category_scope_filter`、`test_org_override_rejected`、`test_supplier_org_param_rejected`；集成 `test_category_scope_sql_filter`；前端无 `orgId` 参数测试 | 组织 A 看不到/改不了 B；显式越权 `orgId` 403；SQL 层过滤；服务端按授权范围 | 两个组织账号实测 |
| AC-08 未授权 403 | 每个权限一个 403 用例：`test_suppliers_require_read`、`test_import_requires_permission`、`test_base_data_manage_requires_permission`、`test_fx_rate_register_requires_permission`；前端 `RequireAction.test.tsx`、`SupplierListPage` 按钮隐藏 | 403 problem+json；安全审计含 actor/action/reason；页面不显示入口；不泄露敏感信息 | 审计表查询 + 页面截图 |
| AC-09 并发与重复提交 | 集成 `test_concurrent_import_same_external_id`（两个 session `asyncio.gather`）；`test_repeat_import_no_new_rows`；API `test_duplicate_import_submission` | `externalId` 只一行；联系人无重复；重复批次不新增；无死锁 | 真实库并发执行 + SQL 计数 |

补充测试：

- 单元：`test_permission_registration_spec03`（6 个编码、角色矩阵、重复/非法编码）、`test_contact_match_key`、`test_decimal_rejects_float_forms`、`test_supplier_status_can_invite_award`。
- 集成：`test_migration_upgrade_from_0002`、`test_migration_downgrade_to_0002_and_upgrade_again`、`test_seed_base_data_idempotent`、`test_seed_base_data_rejects_production`、`test_contact_current_flag_on_removal`。
- API：`test_if_match_required_428`、`test_version_conflict_409`、`test_duplicate_rate_409`、`test_attachment_id_rejected`、`test_invalid_sort_422`、`test_pagination_bounds`。
- 前端：`test_supplier_status_text_not_color_only`、`test_import_422_row_errors`、`test_fx_rate_string_not_float`、`test_base_data_if_match_header`、`test_version_conflict_refresh`、`test_navigation_filters_by_allowed_actions`。

### 7.3 真实 PostgreSQL 与环境

- 集成测试必须设置 `CAIGOU_TEST_DATABASE_URL`，库名以 `_test` 结尾；未设置时按现有约定跳过，CI 必须提供该变量。
- 现有 `tests/conftest.py` 和 `tests/integration/test_migrations.py` 的 `FOUNDATION_SCHEMAS` 需加入 `base`，`EXPECTED_REVISION` 更新为 `20261212_0003`，并在重置库时 `DROP SCHEMA base CASCADE`；否则重复运行会残留表。
- 并发测试使用两个独立 `AsyncSession`，在 `asyncio.gather` 中同时导入同一 `externalId`；断言唯一行与无重复联系人。
- 迁移测试覆盖：从 `20261212_0002` 升级、降级回 `0002`、再次升级；空库升级；重复升级幂等。

### 7.4 质量门禁

- `uv run ruff check .`、`uv run mypy src` 严格通过。
- 后端全量 `pytest`（含真实库用例）通过；新增核心规则覆盖率不低于现有基线要求。
- 前端 `pnpm lint`、`pnpm typecheck`、`pnpm test`、`pnpm build` 通过。
- 所有 AC 至少有一个自动化用例；手工证据在 `test-report.md` 落盘，不用基线结果代替。
- 禁止提交 `.env`、令牌、生产密钥、`seed_base_data` 生产执行记录。

## 8. 迁移与回滚

### 8.1 新增迁移

| 项目 | 内容 |
| --- | --- |
| 文件 | `backend/migrations/versions/20261212_0003_base.py` |
| revision | `20261212_0003` |
| down_revision | `20261212_0002` |
| upgrade | `CREATE SCHEMA IF NOT EXISTS base`；按依赖顺序创建 `currency` → `uom` → `category` → `delivery_location` → `supplier` → `supplier_contact` → `fx_rate_reference` |
| downgrade | 逆序删除 `fx_rate_reference` → `supplier_contact` → `supplier` → `delivery_location` → `category` → `uom` → `currency`；最后 `DROP SCHEMA IF EXISTS base` |
| 既有迁移 | 不修改 `20261212_0001`、`20261212_0002` |

约束命名沿用现有迁移风格：主键 `pk_<table>`、唯一 `uq_<table>_<cols>`、外键 `fk_<table>_<col>_<ref>`、CHECK `ck_<table>_<name>`、索引 `ix_<table>_<cols>`。所有表使用 `timestamptz`、`server_default=sa.text("now()")`、`numeric(20,10)`、`smallint`、`char(3)` 等与 §2 一致的类型。

### 8.2 升级步骤

```bash
cd backend
uv run alembic upgrade head
uv run python -m caigou.cli.bootstrap_iam      # 写入 SPEC-03 权限与角色授权
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_base_data
```

顺序要求：先迁移，再 bootstrap 权限，再 seed 基础数据。`seed_base_data` 依赖 `seed_dev` 已创建的组织；缺少组织时给出明确错误并退出非零。

### 8.3 回滚步骤

仅在开发/测试空库执行：

```bash
cd backend
uv run alembic downgrade 20261212_0002
```

- 按外键逆序删除本 Spec 新表；不触碰 `iam`、`audit`、`ops`。
- 回滚会丢失本 Spec 基础数据；生产不得执行，发布 dry-run 不包含真实回滚。
- 回滚后再次 `upgrade head` 必须成功；集成测试覆盖该往返。

### 8.4 种子与兼容

- 新增 `caigou/cli/seed_base_data.py`：
  - 生产环境（`prod`/`production`）直接拒绝执行；
  - 按自然键幂等：币种 `code`、单位 `code`、类别 `(org_code, code)`、地点 `(org_code, code)`、供应商 `external_id`；
  - 种子内容：CNY/USD/EUR；PCS/KG/SET/HOUR；ORG-HQ/ORG2 的类别与地点；3 个脱敏供应商（ACTIVE/INACTIVE/BLACKLISTED）及脱敏联系人；
  - 双跑第二次 `created=0`；测试断言不产生重复。
- 兼容性：
  - 既有 IAM 登录、`/me`、`/iam/users` 不变；
  - 新增权限只在 bootstrap 后生效，未重新 bootstrap 的旧库不会获得新动作；
  - 下游 Spec 通过稳定 ID/编码引用，不依赖本 Spec 的展示字段；
  - 迁移只新增 `base` schema，不修改既有表。

### 8.5 发布 dry-run 边界

- 本轮“批准上线”只授权合并 `main` 和执行发布 dry-run，不触发真实生产部署。
- dry-run 验证：迁移 `upgrade head`、`bootstrap_iam`、`seed_base_data`（仅测试环境）、`alembic downgrade 20261212_0002` 往返、API 冒烟和前端构建。
- 禁止对生产库执行 `seed_dev` 或 `seed_base_data`；禁止提交任何环境密钥。

## 9. 风险与开放问题

### 9.1 与需求口径的对应

| 口径 | 本方案落点 |
| --- | --- |
| Q1 成本中心/项目不纳入 | 不建表、不建字段；下游 Spec 自行解决 |
| Q2 供应商全局共享；类别/地点按组织 | `base.supplier` 无 `org_id`；`category`/`delivery_location` 有 `org_id` 并在 SQL 层过滤 |
| Q3 基础数据维护仅系统管理员；其他角色只读 | `base_data:manage` 仅 `ADMIN`；`BUYER`/`PURCHASE_MANAGER`/`AUDITOR` 只有 `base_data:read`；汇率登记按 US-07 单列 `fx_rate:register` |
| Q4 附件暂不实现 | `attachment_id` 仅建可空列、无外键、API 不接受写入；响应固定 `null` |
| Q5 状态值与风控 | `ACTIVE/INACTIVE/BLACKLISTED`；`SupplierStatus.can_invite()/can_award()` 表达“停用不得新邀请、黑名单不得邀请和授标”；本 Spec 只提供数据与判定，不实现邀请/授标 |
| Q6 标准 JSON 导入契约 | `POST /suppliers/import` 定义 JSON 请求/响应；前端只接受 `.json`；不实现 CSV 适配器 |

### 9.2 残余风险

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| 外部名单字段长度/联系人规则未拿到真实样例（Q6） | 导入可能因长度/格式校验失败 | 契约给出明确上限；错误定位到行；后续用真实脱敏样例调整适配器，不改变核心 upsert |
| 联系人匹配键与主联系人规则为 TL 技术决定 | 外部数据可能产生“同名无邮箱”冲突 | `match_key` 规则文档化；重复 `match_key` 返回 422 而非静默合并；可在后续 Spec 调整 |
| 汇率唯一键包含来源摘要 | 同日同币种对同来源无法登记第二条 | 更正需更换来源文本/日期；如业务需要版本化，后续 Spec 引入 |
| 供应商全局可见（Q2） | 跨组织敏感信息暴露风险 | 已由用户确认；如后续出现敏感性要求，另开 Spec 增加组织归属/授权 |
| 下游未实现 Q5 硬约束 | 停用/黑名单可能被下游误用 | 本 Spec 提供 `can_invite()/can_award()` 和状态字段；SPEC-06/09/10/11 必须接入并测试 |
| 无通用幂等键 | 非供应商写操作重复提交依赖唯一键/If-Match | 基础数据重复创建返回 409；编辑使用乐观锁；通用幂等由 SPEC-05 负责 |
| 关键词包含搜索无 trigram 索引 | 大数据量下列表变慢 | MVP 供应商量级按万级设计；超过阈值另开性能任务 |
| UUIDv4 与基线 UUIDv7 的差异 | 主键不保证时间排序 | 对外契约不受影响；UUIDv7 作为平台统一升级项，不在本 Spec 引入依赖 |
| 真实 PostgreSQL 未接入基线 | 并发/约束问题可能漏测 | CI 设置 `CAIGOU_TEST_DATABASE_URL`；集成测试为 P0 门禁，未执行不得声称通过 |
| `ADMIN` 数据范围仍受组织限制 | 管理员可能只能维护本组织基础数据 | 通过 IAM 授权扩大组织范围，不在代码中按角色名放行；符合 NFR-001 |
| 迁移测试常量未同步 | 重复测试残留 `base` schema 导致失败 | 设计明确要求更新 `FOUNDATION_SCHEMAS`、`EXPECTED_REVISION` 和重置逻辑 |

### 9.3 开放问题（不阻塞本方案确认）

1. 汇率是否需要“同日同币种对允许多条来源”以及是否需要版本化；本方案先按唯一键约束，后续可按业务反馈扩展。
2. 供应商 `code` 是否需要全局唯一；本方案只对 `externalId` 设唯一，避免外部名单短暂重复编码导致整批失败。
3. 联系人是否必须至少有一个主联系人；本方案允许没有主联系人但产生警告，待真实样例确认后可收紧。
4. 基础数据停用是否需要阻止“新业务选用”的数据库级约束；本方案通过 `status` 和下游查询 `status=ACTIVE` 实现，不建跨 Spec 外键。
5. 供应商导入单批 1000 行、每供应商 20 个联系人是否满足实际名单规模；如不足，按性能测试结果调整上限，不改变事务语义。
