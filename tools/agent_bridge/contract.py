from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

from .errors import ContractError


ROLES = ("pm", "tl", "dev", "qa")
PHASES = ("requirements", "design", "implementation", "review", "qa", "release", "governance")
REQUIRED_FIELDS = (
    "task_id",
    "spec",
    "role",
    "phase",
    "base_branch",
    "allowed_paths",
    "forbidden_paths",
    "depends_on",
    "allowed_tools",
    "timeout_seconds",
    "verification",
)
METADATA_PATTERN = re.compile(r"<!--\s*\n?(.*?)\n?\s*-->", re.DOTALL)
TASK_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def parse_contract_text(text: str) -> dict[str, Any]:
    """从 Markdown 的 HTML 注释中提取并校验 TOML 元数据。"""
    match = METADATA_PATTERN.search(text)
    if not match:
        raise ContractError("未找到 HTML 注释包裹的 TOML 元数据")
    try:
        data = tomllib.loads(match.group(1))
    except tomllib.TOMLDecodeError as exc:
        raise ContractError(f"TOML 元数据解析失败: {exc}") from exc
    return validate_contract(data)


def load_contract(path: str | Path) -> dict[str, Any]:
    """读取任务契约文件并返回已校验的元数据。"""
    contract_path = Path(path).expanduser()
    if not contract_path.is_file():
        raise ContractError(f"任务契约不存在: {contract_path}")
    data = parse_contract_text(contract_path.read_text(encoding="utf-8"))
    data["contract_path"] = str(contract_path.resolve())
    return data


def validate_contract(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ContractError("TOML 元数据必须是键值表")

    missing = [field for field in REQUIRED_FIELDS if field not in data]
    if missing:
        raise ContractError(f"缺少必填字段: {', '.join(sorted(missing))}")

    task_id = _require_non_empty_string(data, "task_id")
    if not TASK_ID_PATTERN.match(task_id) or ".." in task_id or "/" in task_id:
        raise ContractError(f"task_id 非法: {task_id}")

    _require_non_empty_string(data, "spec")

    role = _require_non_empty_string(data, "role")
    if role not in ROLES:
        raise ContractError(f"非法 role: {role}；必须是 {', '.join(ROLES)}")

    phase = _require_non_empty_string(data, "phase")
    if phase not in PHASES:
        raise ContractError(f"非法 phase: {phase}；必须是 {', '.join(PHASES)}")

    _require_non_empty_string(data, "base_branch")

    allowed_paths = _require_string_list(data, "allowed_paths")
    forbidden_paths = _require_string_list(data, "forbidden_paths")
    depends_on = _require_string_list(data, "depends_on")
    allowed_tools = _require_string_list(data, "allowed_tools", allow_empty=False)
    verification = _require_string_list(data, "verification")

    for item in depends_on:
        if not TASK_ID_PATTERN.match(item) or ".." in item:
            raise ContractError(f"depends_on 中存在非法任务号: {item}")

    timeout = data["timeout_seconds"]
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        raise ContractError("timeout_seconds 必须为正整数")

    if "revision" in data:
        revision = data["revision"]
        if isinstance(revision, bool) or not isinstance(revision, int) or revision <= 0:
            raise ContractError("revision 必须为正整数")
    if "title" in data and not isinstance(data["title"], str):
        raise ContractError("title 必须为字符串")

    normalized = dict(data)
    normalized["allowed_paths"] = [normalize_repo_path(item) for item in allowed_paths]
    normalized["forbidden_paths"] = [normalize_repo_path(item) for item in forbidden_paths]
    normalized["depends_on"] = depends_on
    normalized["allowed_tools"] = allowed_tools
    normalized["verification"] = verification
    normalized["role"] = role
    normalized["phase"] = phase
    return normalized


def normalize_repo_path(value: str) -> str:
    """规范化仓库相对路径，保留目录前缀的尾部斜杠。"""
    raw = value.strip()
    if not raw:
        raise ContractError("路径不能为空")
    if "\\" in raw:
        raise ContractError(f"路径必须使用 '/' 分隔: {value}")
    if raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
        raise ContractError(f"路径必须为仓库相对路径: {value}")
    is_dir = raw.endswith("/")
    parts = [part for part in raw.split("/") if part not in {"", "."}]
    if not parts:
        raise ContractError(f"路径不能为空: {value}")
    if any(part == ".." for part in parts):
        raise ContractError(f"路径不得包含 '..': {value}")
    normalized = "/".join(parts)
    return normalized + "/" if is_dir else normalized


def _require_non_empty_string(data: dict[str, Any], field: str) -> str:
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"字段 {field} 必须为非空字符串")
    return value.strip()


def _require_string_list(
    data: dict[str, Any],
    field: str,
    *,
    allow_empty: bool = True,
) -> list[str]:
    value = data.get(field)
    if not isinstance(value, list):
        raise ContractError(f"字段 {field} 必须为字符串列表")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise ContractError(f"字段 {field} 必须为字符串列表")
    if not allow_empty and not value:
        raise ContractError(f"字段 {field} 不得为空列表")
    return [item.strip() for item in value]
