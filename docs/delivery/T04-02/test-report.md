# T04-02 附件绑定与下载授权 测试报告

| 项目 | 内容 |
| --- | --- |
| 任务号 | T04-02 |
| Revision | 1 |
| 阶段 | 测试（QA） |
| 角色 | QA |
| 结论 | PASS |
| 日期 | 2026-12-13 |
| 代码提交 | `eaad51e`（实现与审查修复） |

## 1. 测试结论

附件绑定、下载授权、撤销和不可变保护满足已确认需求。未发现阻断缺陷。

## 2. 验收标准覆盖

| AC | 场景 | 结果 | 证据 |
| --- | --- | --- | --- |
| AC-01 | 绑定成功 | 通过 | `test_bind_is_idempotent_and_lists_links` |
| AC-02 | 绑定幂等与冲突 | 通过 | 同上；`test_role_conflict_and_not_clean` |
| AC-03 | 下载授权成功 | 通过 | `test_download_creator_and_subject_reader` |
| AC-04 | 越权/未就绪拒绝 | 通过 | `test_bind_requires_permission_and_subject_write`、`test_cross_org_bind_is_hidden`、`test_download_denied_without_subject_access`、`test_role_conflict_and_not_clean` |
| AC-05 | 撤销后不可用 | 通过 | `test_revoke_blocks_download_and_bind` |
| AC-06 | 不可变关系保护 | 通过 | `test_revoke_immutable_link_is_rejected` |
| AC-07 | 绑定/下载/撤销可追溯 | 通过 | API 测试断言 `attachment.linked`、`attachment.download_denied`、`attachment.revoked` |

## 3. 自动化测试

```bash
cd backend
uv run ruff check .
uv run mypy src
CAIGOU_TEST_DATABASE_URL=postgresql+asyncpg://caigou:caigou@localhost:5432/caigou_test uv run pytest -o addopts="" -q
```

结果：

- ruff：All checks passed。
- mypy：Success，57 个源文件。
- pytest：`248 passed, 1 warning in 52.35s`。

T04-02 定向：

```bash
uv run pytest tests/unit/test_doc_link_policy.py tests/api/test_attachment_links.py -q
```

结果：11 passed（单元 3 + API 8）。

迁移：

- 空库升级到 `20261213_0005`、回退到 base、再升级通过。
- head → `20261212_0002` → head 通过，`doc.attachment_link` 正确删除/重建。

前端回归：

- `pnpm lint`、`pnpm typecheck`、`pnpm test`（26 文件/156 tests）、`pnpm build` 全部通过。

## 4. CI 状态

- backend：通过。
- frontend：通过（一次已知 jsdom teardown 波动后同 commit 重跑通过）。
- agent-bridge：通过。
- delivery-gate：预期未就绪失败。

## 5. 残余风险

- 真实 S3/MinIO 下载 URL 未做网络冒烟（T04-01 已记录镜像拉取不可用）；预签名逻辑由单元/内存替身覆盖。
- 业务对象授权默认拒绝，需 SPEC-06 起注册真实 authorizer。
- 不可变冻结由业务 Spec 接入；本任务用测试 authorizer 验证。
- 跨组织管理员撤销受组织范围限制。

## 6. 结论

QA 通过，可进入发布准备。
