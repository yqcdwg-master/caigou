"""文件意图校验与文件头嗅探。"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

from caigou.platform.doc.values import (
    ALLOWED_CONTENT_TYPES,
    CONTENT_TYPE_ALIASES,
    FORBIDDEN_CONTENT_TYPES,
    MAX_CONTENT_TYPE_LENGTH,
    MAX_FILE_NAME_LENGTH,
    MAX_SHA256_LENGTH,
    DocValidationError,
)


SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x1f\x7f]")

PDF_SIGNATURE = b"%PDF-"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"

ZIP_MAX_ENTRIES = 2048
ZIP_MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
ZIP_MAX_COMPRESSION_RATIO = 100


@dataclass(frozen=True, slots=True)
class IntentValidation:
    file_name: str
    content_type: str
    size_bytes: int
    sha256: str


def normalize_content_type(value: str) -> str:
    base = value.split(";", 1)[0].strip().lower()
    return CONTENT_TYPE_ALIASES.get(base, base)


def validate_file_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise DocValidationError("fileName", "文件名不能为空")
    if len(name) > MAX_FILE_NAME_LENGTH:
        raise DocValidationError(
            "fileName", f"文件名长度不能超过 {MAX_FILE_NAME_LENGTH}"
        )
    if name in {".", ".."} or "/" in name or "\\" in name:
        raise DocValidationError("fileName", "文件名不能包含路径分隔符")
    if CONTROL_CHAR_PATTERN.search(name):
        raise DocValidationError("fileName", "文件名不能包含控制字符")
    return name


def validate_sha256(value: str) -> str:
    normalized = value.strip().lower()
    if len(normalized) != MAX_SHA256_LENGTH or SHA256_PATTERN.fullmatch(normalized) is None:
        raise DocValidationError("sha256", "SHA-256 必须是 64 位小写十六进制字符串")
    return normalized


def validate_content_type(value: str) -> str:
    if len(value) > MAX_CONTENT_TYPE_LENGTH:
        raise DocValidationError(
            "contentType", f"Content-Type 长度不能超过 {MAX_CONTENT_TYPE_LENGTH}"
        )
    normalized = normalize_content_type(value)
    if normalized in FORBIDDEN_CONTENT_TYPES:
        raise DocValidationError(
            "contentType",
            "不允许上传 HTML、SVG、脚本或可执行文件",
            code="ATTACHMENT_TYPE_NOT_ALLOWED",
        )
    if normalized not in ALLOWED_CONTENT_TYPES:
        raise DocValidationError(
            "contentType",
            "仅允许 PDF、PNG、JPEG、DOCX 和 XLSX 文件",
            code="ATTACHMENT_TYPE_NOT_ALLOWED",
        )
    return normalized


def validate_size_bytes(value: int, *, max_bytes: int) -> int:
    if value <= 0:
        raise DocValidationError("sizeBytes", "字节数必须大于 0")
    if value > max_bytes:
        raise DocValidationError(
            "sizeBytes",
            f"文件大小不能超过 {max_bytes} 字节",
            code="ATTACHMENT_TOO_LARGE",
        )
    return value


def validate_intent(
    *,
    file_name: str,
    content_type: str,
    size_bytes: int,
    sha256: str,
    max_bytes: int,
) -> IntentValidation:
    return IntentValidation(
        file_name=validate_file_name(file_name),
        content_type=validate_content_type(content_type),
        size_bytes=validate_size_bytes(size_bytes, max_bytes=max_bytes),
        sha256=validate_sha256(sha256),
    )


def _detect_ooxml(data: bytes) -> str | None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if not infos:
                return None
            if len(infos) > ZIP_MAX_ENTRIES:
                raise DocValidationError(
                    "file",
                    "压缩包条目数量超过限制",
                    code="ATTACHMENT_TYPE_NOT_ALLOWED",
                )
            names = {info.filename for info in infos}
            if "[Content_Types].xml" not in names:
                return None
            if any("vbaProject.bin" in name for name in names):
                raise DocValidationError(
                    "file",
                    "不允许上传启用宏的 Office 文档",
                    code="ATTACHMENT_TYPE_NOT_ALLOWED",
                )
            total_uncompressed = sum(info.file_size for info in infos)
            total_compressed = sum(info.compress_size for info in infos)
            if total_uncompressed > ZIP_MAX_UNCOMPRESSED_BYTES:
                raise DocValidationError(
                    "file",
                    "压缩包解压后体积超过限制",
                    code="ATTACHMENT_TYPE_NOT_ALLOWED",
                )
            if total_compressed > 0 and (
                total_uncompressed / total_compressed > ZIP_MAX_COMPRESSION_RATIO
            ):
                raise DocValidationError(
                    "file",
                    "压缩包压缩比超过限制",
                    code="ATTACHMENT_TYPE_NOT_ALLOWED",
                )
            if any(name.startswith("word/") for name in names):
                return (
                    "application/vnd.openxmlformats-officedocument"
                    ".wordprocessingml.document"
                )
            if any(name.startswith("xl/") for name in names):
                return (
                    "application/vnd.openxmlformats-officedocument"
                    ".spreadsheetml.sheet"
                )
            return None
    except zipfile.BadZipFile:
        return None


def detect_content_type(data: bytes) -> str:
    """以文件头/结构为准返回规范 Content-Type；不允许时抛错。"""

    if data.startswith(PDF_SIGNATURE):
        return "application/pdf"
    if data.startswith(PNG_SIGNATURE):
        return "image/png"
    if data.startswith(JPEG_SIGNATURE):
        return "image/jpeg"
    if data.startswith(b"PK\x03\x04"):
        detected = _detect_ooxml(data)
        if detected is not None:
            return detected
    raise DocValidationError(
        "file",
        "文件内容不是允许的 PDF、PNG、JPEG、DOCX 或 XLSX",
        code="ATTACHMENT_TYPE_NOT_ALLOWED",
    )


def ensure_declared_matches_detected(
    declared: str, detected: str, *, field: str = "contentType"
) -> None:
    if normalize_content_type(declared) != detected:
        raise DocValidationError(
            field,
            "声明的 Content-Type 与文件内容不一致",
            code="ATTACHMENT_TYPE_NOT_ALLOWED",
        )
