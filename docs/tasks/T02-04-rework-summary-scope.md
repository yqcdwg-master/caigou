# T02-04 返工：列表摘要聚合归属组织与部门

你是受开发经理管理的员工 agent。T02-04 主体已实现并通过测试，本任务只修正验收发现的一处语义偏差，不扩大功能范围。

## 必读

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md` §6.4、§7.3
- 当前 `backend/src/caigou/platform/iam/repository.py`
- 当前 `backend/tests/api/conftest.py`、`backend/tests/api/test_iam_users.py`

## 发现的问题

`GET /api/v1/iam/users` 的 `orgIds/deptIds` 应基于所有启用授权聚合归属字段：

- `ORG` 授权包含 `org_id`；
- `DEPT` 授权同时包含 `org_id`、`dept_id`；
- `SELF` 授权也可记录归属 `org_id`、`dept_id`。

当前 `_aggregate_assignments` 只把 `ORG` 的 `org_id` 放入 `orgIds`、只把 `DEPT` 的 `dept_id` 放入 `deptIds`，导致 SELF 申请人、DEPT 采购员的组织编号在摘要中丢失，和“基于启用授权聚合”不一致。该聚合用于展示，不是授权判断；不得把 SELF 归属变成 Principal 授权范围。

## 修改

1. 修正 repository 聚合：对每个启用角色授权，非空 `org_id` 都加入 `orgIds`，非空 `dept_id` 都加入 `deptIds`，并保持去重、稳定排序。
2. 同步修正测试 Fake 仓储的 `_summary`，保持契约一致。
3. 在 `test_iam_users.py` 增加断言：
   - `dev-applicant`（SELF + HQ/IT）摘要的 `orgIds=[HQ]`、`deptIds=[IT]`、`roles=["APPLICANT"]`；
   - `dev-dept-buyer`（DEPT + HQ/IT）摘要的 `orgIds=[HQ]`、`deptIds=[IT]`；
   - 有 `q` 过滤时 `totalElements` 与返回集合一致。
4. 不修改 API 契约、Principal 范围语义、审计、前端或迁移。

## 验证

```bash
cd backend
./.venv/bin/ruff check .
./.venv/bin/mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test \
  ./.venv/bin/pytest -q
```

## 报告

列出修正点、新增断言、测试结果；不要执行 `git commit` 或 `git push`。
