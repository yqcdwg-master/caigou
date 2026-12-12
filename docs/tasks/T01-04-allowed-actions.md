# 任务 T01-04：allowedActions 权限动作展示骨架

本次只实现 SPEC-01 的 T01-04；不做真实鉴权、角色判断或业务按钮。

## 必读

- `docs/specs/SPEC-01-frontend-foundation/spec.md` 第 7.1 节
- `docs/specs/SPEC-01-frontend-foundation/tasks.md` 的 T01-04

## 目标

建立服务端 `allowedActions` 驱动的展示层权限工具：离线动作默认隐藏，允许时展示，需要解释时渲染禁用态。

## 必须完成

- `src/shared/permissions/allowedActions.ts`：
  - `AllowedAction`（不透明 string）。
  - `ActionGate` 类型。
  - `isActionAllowed(allowedActions, action)`。
  - 不做角色、状态、页面的自行推断。
- `src/shared/ui/ActionButton.tsx`：
  - 基于 Ant Design `Button`。
  - Props：`action`、`allowedActions`、`mode?: 'hide' | 'disable'`、`children`、`onClick`，以及合理的 Button props 扩展。
  - `mode='hide'`（默认）：动作不在 allowedActions 时不渲染。
  - `mode='disable'`：动作不在 allowedActions 时渲染禁用按钮，并显示“当前操作不可用”提示（可用 Tooltip 或等价方式）。
  - 动作允许时正常渲染并可点击。
- 测试：
  - `allowedActions.test.ts`：允许/不允许/空集合/重复项。
  - `ActionButton.test.tsx`：默认隐藏、允许渲染、disable 模式禁用与提示、点击回调。
  - 如需要 jest-dom matcher，可在测试文件内 `import '@testing-library/jest-dom/vitest'`；不要新增全局 setup（留给 T01-06）。

## 范围

只允许修改/新增：

- `frontend/src/shared/permissions/**`
- `frontend/src/shared/ui/ActionButton.tsx`
- `frontend/src/shared/ui/ActionButton.test.tsx`

不得修改 backend、docs、.github、依赖、锁文件、`src/app/**` 或其他 shared 模块。

## 验证

```bash
cd frontend
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

## 提交

```bash
git add frontend/src/shared/permissions frontend/src/shared/ui/ActionButton.tsx frontend/src/shared/ui/ActionButton.test.tsx
git commit -m "feat(frontend): add allowed action gate (T01-04)"
```

## 最终回复

报告：文件、hide/disable 行为、测试结果、commit hash、遗留问题。
