# 任务：返工 SPEC-02 错误码一致性

你是受开发经理管理的员工 agent。本次只修正 SPEC-02 规格文档，不实现代码。

## 背景

SPEC-02 初稿已生成。经理复核发现动作权限拒绝码与上游技术基线冲突：

- `docs/06-采购系统MVP技术设计基线.md` 第 6.4 节定义无动作权限为 `403 ACCESS_DENIED`。
- 初稿按早期任务包的示例写成了 `403 FORBIDDEN`。

经理现决定统一采用上游基线 `ACCESS_DENIED`。这是一项已决事项，不再保留为待确认项。

## 允许修改

- `docs/specs/SPEC-02-iam-and-data-scope/spec.md`
- `docs/specs/SPEC-02-iam-and-data-scope/tasks.md`

不得修改其他文件，不得开始代码实现。

## 必做修改

1. 将 `spec.md` 中所有表示“缺少动作权限”的 `FORBIDDEN` 统一替换为 `ACCESS_DENIED`，包括：
   - 对象级规则；
   - 错误契约表；
   - 404/403 边界说明；
   - 验收场景；
   - 测试计划；
   - 其他正文或表格引用。
2. 保留 `DATA_SCOPE_DENIED`、`USER_DISABLED`、`USER_NOT_PROVISIONED`、`RESOURCE_NOT_FOUND` 等错误码不变。
3. 将 §16 的 Q-02 改为经理已决记录，明确采用 `ACCESS_DENIED`；不得继续写“本 Spec 采用 FORBIDDEN”。
4. 检查 `tasks.md` 是否有相关错误码引用，如有同步修正。
5. 全文执行 `rg -n "FORBIDDEN"`，允许结果为空；若确有非“动作权限拒绝”含义的英文单词，必须说明并保持上下文正确。
6. 核对 SPEC-02 状态、任务数量、人日合计、AC 数量和错误契约内部一致性。

## 验证命令

```bash
rg -n "FORBIDDEN|ACCESS_DENIED|DATA_SCOPE_DENIED" \
  docs/specs/SPEC-02-iam-and-data-scope/spec.md \
  docs/specs/SPEC-02-iam-and-data-scope/tasks.md
git diff --check
git status --short
```

## 最终回复

报告修改位置、Q-02 的最终表述、验证命令结果，并确认未修改允许范围外文件。
