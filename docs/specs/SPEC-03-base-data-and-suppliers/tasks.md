# SPEC-03 执行任务

规则：

- 每个任务不超过 2 人日。
- 每个任务必须有修改范围和验证方式。
- 任务完成后勾选并记录证据。
- 发现范围外问题，新增任务或新开 Spec，不直接夹带。
- 规格阶段所有任务为 `TODO`；实现开始后按实际完成情况更新状态，标记 `DONE` 必须附执行记录证据。

| ID | 任务 | 修改范围 | 验证方式 | 人日 | 状态 |
| --- | --- | --- | --- | --- | --- |
| T03-01 | 基础数据迁移、ORM、模型和种子 | 新增 `base` schema 迁移、ORM、枚举/值对象、幂等开发 seed、迁移测试 | 空库升级、重复升级、回退/再升级；唯一约束和 CHECK；seed 双跑幂等；`ruff`、`mypy`、定向测试 | 1.5 | DONE |
| T03-02 | 供应商导入与查询 | `platform/base/` 供应商服务/仓储、导入校验、单事务 upsert、联系人、API 和权限 | 首次导入、重复导入、结构错误整批回滚、并发同 `externalId`；API 测试和 SQL 查询断言 | 1.5 | DONE |
| T03-03 | 基础数据与手工汇率 API | 类别、单位、币种、地点、汇率服务/仓储/API；权限注册和 bootstrap 授权 | CRUD/查询正例，编码唯一、组织范围、停用/启用、非法币种、汇率精度负例 | 1.5 | DONE |
| T03-04 | 前端供应商列表与导入 | 路由、导航、供应商列表、状态风险、导入表单/结果、类型化 API client | `pnpm lint`、`pnpm typecheck`、`pnpm test`；allowedActions、403、错误提示和刷新 | 1.0 | DONE |
| T03-05 | 前端基础数据与汇率页面 | 类别/单位/币种/地点查询维护页、汇率依据页、表单校验和测试 | 表单/列表测试、权限门禁、十进制字符串不被转浮点、错误展示 | 1.0 | DONE |
| T03-06 | 集成回归与验收证据 | API/迁移/幂等/权限回归、README、本 Spec 与 tasks 证据 | 后端全量测试、真实 PostgreSQL 迁移与 seed、前端全量测试和 build、手工验收记录 | 1.0 | DONE |
| T03-07 | TL/QA 发现的缺陷修复与收尾 | 仅限返工契约允许的实现、测试和证据路径 | 按返工契约逐项复跑；关联 AC 和负例 | 1.0 | TODO（已拆为独立维护任务，不阻塞本 Spec） |

## 执行记录

| 日期 | 任务 | 结果 | 证据 | 备注 |
| --- | --- | --- | --- | --- |
| 2026-12-12 | 规格与开工 | 进行中 | 本 `spec.md`、`tasks.md`、`docs/tasks/SPEC-03-01-base-data-suppliers.md` | SPEC-02 已完成；先执行 PM 需求阶段 |
| 2026-12-12 | 开发前基线 | 通过 | 后端 65 passed/9 skipped、Ruff、mypy；前端 17 文件/104 tests | 未连接真实测试库；前端测试有既有 jsdom `getComputedStyle` 噪声 |
| 2026-12-13 | T03-01～T03-06 | DONE | `docs/delivery/SPEC-03-01/implementation.md`、[test-report.md](../../delivery/SPEC-03-01/test-report.md) | 后端 216 passed（真实 PostgreSQL 迁移/约束/导入幂等/种子）；前端 26 文件/156 tests；Ruff、mypy、lint、typecheck、build 全绿 |
| 2026-12-13 | 交付合并 | 已合入 `main` | PR #6 `65ea514` | 需求/方案/上线审批齐全，`dry-run` 发布 |
| 2026-12-13 | T03-07 前端测试确定性 | 转独立维护任务 | `docs/tasks/T03-07-test-determinism.md` | 由 CI flake 暴露，单独交付，不阻塞本 Spec 功能验收 |
