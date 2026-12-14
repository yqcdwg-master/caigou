# SPEC-05-01 实现摘要

## T05-01 幂等键解析、仓储与依赖注入（DONE）

### 修改文件

新增：

- `backend/src/caigou/platform/ops/__init__.py`
- `backend/src/caigou/platform/ops/idempotency/__init__.py`
- `backend/src/caigou/platform/ops/idempotency/models.py`（复用 `ops.idempotency_key`）
- `backend/src/caigou/platform/ops/idempotency/errors.py`
- `backend/src/caigou/platform/ops/idempotency/service.py`（路径规范化、操作名、请求哈希、键校验）
- `backend/src/caigou/platform/ops/idempotency/repository.py`（`ON CONFLICT DO NOTHING` 占位与读取）
- `backend/src/caigou/api/idempotency.py`（`get_idempotency_context` 依赖）
- `backend/tests/unit/test_idempotency_values.py`
- `backend/tests/integration/test_idempotency_repository.py`
- `backend/tests/api/test_idempotency_dependency.py`

### 行为

- 缺少或非法 `Idempotency-Key` 返回 `400 VALIDATION_FAILED`；依赖在认证之后执行，未认证请求不创建幂等记录。
- `operation = "METHOD normalized-path"`，长度上限 160；请求体按原始字节计算 SHA-256。
- 占位由唯一约束 `uq_idempotency_scope` 保证并发安全，冲突时返回已有记录。
- 本子任务不提交幂等状态机与响应重放，留给 T05-02。

### 验证

- `ruff check src tests`：通过。
- `mypy src`：通过，70 个源文件。
- 定向测试：`test_idempotency_values.py` 16 passed；`test_idempotency_repository.py` 4 passed；`test_idempotency_dependency.py` 5 passed（真实 PostgreSQL）。
- 后端全量：285 passed、1 skipped。

## T05-02～T05-06

未开始。
