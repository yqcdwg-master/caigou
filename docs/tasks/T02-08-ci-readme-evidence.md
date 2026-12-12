# T02-08：CI、README 与验收证据

你是受开发经理管理的员工 agent。本任务只做最终集成文档、CI 门禁和验收证据，不新增业务功能。

## 前置

T02-01～T02-07 已完成并由经理验收。先读取当前实现和测试，不假设旧行为。

## 目标

### 1. CI

检查并更新：

- `.github/workflows/backend.yml`
- `.github/workflows/frontend.yml`

要求：

- 后端 CI 在 `CAIGOU_ENVIRONMENT=test` 下提供合法测试配置，避免认证启动守卫失败。
- 迁移验证到 `20261212_0002`。
- 增加 `bootstrap_iam`、`seed_dev` 至少各两次的幂等验证（在 CI 临时数据库上）。
- 保持 `ruff`、`mypy`、`pytest`、前端 `lint/typecheck/test/build`。
- 不在 CI 启动 Dex 做单元测试；不写入任何真实密钥。

### 2. README

新建根 `README.md`，并更新 `backend/README.md`、`frontend/README.md`：

- 项目结构、前置条件。
- 完整本地启动：`postgres` + `dex`、后端迁移、bootstrap、seed、后端/前端启动。
- 开发账号、密码 `password` 仅限本地。
- Dex `federated:id` 与 `federated_claims.user_id` 映射说明。
- 新端点 `/api/v1/me`、`/api/v1/iam/users`、`/api/v1/iam/users/{id}`。
- 401/403/404 problem+json 契约。
- 测试命令和已知限制（生产 OIDC 待接入、无 IAM 写接口）。
- 不复制整份 Spec。

### 3. 验收证据

更新 `docs/specs/SPEC-02-iam-and-data-scope/spec.md` §14 和 `tasks.md`：

- 实际执行的后端/前端测试数量与结果。
- migration 序列结果。
- bootstrap/seed 两次幂等计数。
- `/me`、IAM 列表/详情、401/403/404 脱敏响应样例。
- 审计事件样例（可来自测试库）。
- 前端构建结果。
- 明确区分“本地已验证”和“远端 CI / 真实浏览器尚未验证”；不得虚构。
- 更新 T02-01～T02-08 状态和 commit 证据（commit 由经理后续填写；未提交项不要写伪 commit）。

### 4. 最终验证

```bash
docker compose config
docker compose up -d postgres dex
curl -fsS http://localhost:5556/dex/.well-known/openid-configuration

cd backend
uv sync --frozen
uv run ruff check .
uv run mypy src
uv run pytest
uv run alembic upgrade head
uv run python -m caigou.cli.bootstrap_iam
CAIGOU_ENVIRONMENT=local uv run python -m caigou.cli.seed_dev

cd ../frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

不得对非本地/非测试数据库执行 `downgrade base`。

## 禁止

- 不新增业务功能、不改 API 契约、不重写认证/范围实现。
- 不写真实令牌、密码 hash 以外的 secret、公司 OIDC 参数。
- 不执行 `git commit` 或 `git push`。

## 报告

列出 CI 变化、README 入口、测试计数、验收证据、未验证项和遗留风险。
