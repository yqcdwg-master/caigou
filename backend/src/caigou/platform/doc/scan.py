"""可插拔文件扫描接口与默认结构校验实现。"""

from __future__ import annotations

from typing import Protocol

from caigou.platform.doc.validation import detect_content_type
from caigou.platform.doc.values import (
    SCAN_CLEAN,
    SCAN_INFECTED,
    DocValidationError,
    ScanResult,
)


class FileScanner(Protocol):
    async def scan(self, *, data: bytes, content_type: str) -> ScanResult: ...


class StructuralFileScanner:
    """默认实现：只做文件结构校验，不冒充杀毒引擎。"""

    engine = "structural"

    async def scan(self, *, data: bytes, content_type: str) -> ScanResult:
        try:
            detected = detect_content_type(data)
        except DocValidationError as exc:
            if exc.code == "ATTACHMENT_TYPE_NOT_ALLOWED":
                return ScanResult(
                    engine=self.engine,
                    result=SCAN_INFECTED,
                    signature="STRUCTURE_MISMATCH",
                )
            raise
        if detected != content_type:
            return ScanResult(
                engine=self.engine,
                result=SCAN_INFECTED,
                signature="CONTENT_TYPE_MISMATCH",
            )
        return ScanResult(engine=self.engine, result=SCAN_CLEAN)


class UnavailableFileScanner:
    """外部扫描引擎未接入时显式失败，避免静默放行。"""

    async def scan(self, *, data: bytes, content_type: str) -> ScanResult:
        raise RuntimeError("外部文件扫描引擎未配置")
