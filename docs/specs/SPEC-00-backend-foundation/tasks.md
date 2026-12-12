# SPEC-00 执行任务

当前基线：

- FastAPI 应用、错误契约、SQLAlchemy async Session、Alembic 基础迁移和 5 个单元测试已完成。
- `uv.lock`、本地 PostgreSQL 16 Compose、真实数据库迁移测试、CI 和运行文档已完成本地验证。
- 远端 CI 首次运行记录待仓库建立后留档。

| ID | 任务 | 修改范围 | 验证方式 | 人日 | 状态 |
| --- | --- | --- | --- | --- | --- |
| T00-01 | 锁定依赖并验证干净安装 | `backend/pyproject.toml`、`backend/uv.lock`、README | 干净环境 `uv sync --frozen`；导入 FastAPI 应用 | 0.5 | DONE |
| T00-02 | 建立本地 PostgreSQL Compose | 根目录 `compose.yaml`、`.env.example`、README | `docker compose up -d postgres`；健康检查通过 | 0.5 | DONE |
| T00-03 | 增加真实数据库迁移测试 | `backend/tests/integration/`、CI 环境 | 空库 upgrade → downgrade → upgrade | 1.0 | DONE |
| T00-04 | 建立 CI 门禁 | `.github/workflows/backend.yml` 或公司流水线 | PR 上 Ruff、mypy、pytest、Alembic 全通过 | 1.0 | DONE（本地等价验证，远端首跑待留档） |
| T00-05 | 补齐静态检查和模块规则 | `backend/pyproject.toml`、`backend/src/` | `ruff check .`、`mypy src` 通过 | 0.5 | DONE |
| T00-06 | 补齐运行和故障排查文档 | `backend/README.md`、本文档 | 新成员按文档可启动；验证记录完整 | 0.5 | DONE |

## 执行记录

| 日期 | 任务 | 结果 | 证据 | 备注 |
| --- | --- | --- | --- | --- |
| 2026-12-12 | 初始骨架 | 已完成 | 4 passed；Alembic SQL 可生成 | 由前期工程脚手架产生 |
| 2026-12-12 | T00-01 | 已完成 | `uv.lock`；`uv sync --frozen` 安装 44 个包 | 使用项目 `.venv`，不依赖全局 Python 包 |
| 2026-12-12 | T00-02 | 已完成 | `compose.yaml`；`caigou-postgres` 状态 `healthy` | `pull_policy: missing`，本机已有镜像可直接启动 |
| 2026-12-12 | T00-03 | 已完成 | `6 passed`；`upgrade head → downgrade base → upgrade head` 成功 | 校验 6 张基础表和 3 个 schema |
| 2026-12-12 | T00-04 | 已完成 | `.github/workflows/backend.yml` 含 7 个步骤，YAML 解析通过 | 本地执行了与 CI 相同的 Ruff、mypy、pytest、迁移序列 |
| 2026-12-12 | T00-05 | 已完成 | `ruff check .` 通过；`mypy src` 通过（13 个文件） | 配置 first-party `src` 与 import 空行规则 |
| 2026-12-12 | T00-06 | 已完成 | README 含启动、环境变量、验证、迁移和故障排查 | 真实 HTTP 存活/就绪响应已记录 |

