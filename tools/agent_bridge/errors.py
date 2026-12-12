from __future__ import annotations


class BridgeError(Exception):
    """agent_bridge 可预期的业务错误。"""


class ContractError(BridgeError):
    """任务契约格式或字段非法。"""


class DeliveryError(BridgeError):
    """交付状态非法或不存在。"""


class WorktreeError(BridgeError):
    """Git worktree 或分支操作失败。"""


class ConcurrencyLimitError(BridgeError):
    """活动交付数量超过并发上限。"""


class PathOverlapError(BridgeError):
    """两个活动交付的 allowed_paths 发生重叠。"""


class ApprovalError(BridgeError):
    """审批记录非法、产物缺失或哈希不匹配。"""
