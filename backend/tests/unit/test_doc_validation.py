"""附件文件头嗅探与意图校验单元测试。"""

from __future__ import annotations

import hashlib
import io
import zipfile

import pytest

from caigou.platform.doc.validation import (
    detect_content_type,
    ensure_declared_matches_detected,
    validate_content_type,
    validate_file_name,
    validate_intent,
    validate_sha256,
)
from caigou.platform.doc.values import DocValidationError


PDF_DATA = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"
PNG_DATA = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
JPEG_DATA = b"\xff\xd8\xff\xe0" + b"\x00" * 16


def _ooxml(*names: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.writestr(name, "x" * 64)
    return buffer.getvalue()


def test_detect_pdf_png_jpeg() -> None:
    assert detect_content_type(PDF_DATA) == "application/pdf"
    assert detect_content_type(PNG_DATA) == "image/png"
    assert detect_content_type(JPEG_DATA) == "image/jpeg"


def test_detect_docx_and_xlsx() -> None:
    docx = _ooxml("[Content_Types].xml", "word/document.xml")
    xlsx = _ooxml("[Content_Types].xml", "xl/workbook.xml")
    assert detect_content_type(docx).endswith("wordprocessingml.document")
    assert detect_content_type(xlsx).endswith("spreadsheetml.sheet")


def test_macro_enabled_office_document_is_rejected() -> None:
    docx = _ooxml(
        "[Content_Types].xml", "word/document.xml", "word/vbaProject.bin"
    )
    with pytest.raises(DocValidationError) as exc:
        detect_content_type(docx)
    assert exc.value.code == "ATTACHMENT_TYPE_NOT_ALLOWED"


def test_html_and_unknown_binary_are_rejected() -> None:
    for data in (b"<html><body>x</body></html>", b"MZ\x90\x00", b"random"):
        with pytest.raises(DocValidationError) as exc:
            detect_content_type(data)
        assert exc.value.code == "ATTACHMENT_TYPE_NOT_ALLOWED"


def test_declared_type_must_match_content() -> None:
    with pytest.raises(DocValidationError) as exc:
        ensure_declared_matches_detected("application/pdf", "image/png")
    assert exc.value.code == "ATTACHMENT_TYPE_NOT_ALLOWED"


def test_validate_file_name_rules() -> None:
    assert validate_file_name("  规格书.pdf  ") == "规格书.pdf"
    for bad in ("", "../x.pdf", "a/b.pdf", "a\\b.pdf", "a\x00.pdf"):
        with pytest.raises(DocValidationError):
            validate_file_name(bad)


def test_validate_sha256_rules() -> None:
    digest = hashlib.sha256(PDF_DATA).hexdigest()
    assert validate_sha256(digest.upper()) == digest
    with pytest.raises(DocValidationError):
        validate_sha256("abc")
    with pytest.raises(DocValidationError):
        validate_sha256("z" * 64)


def test_validate_content_type_aliases_and_forbidden() -> None:
    assert validate_content_type("image/jpg") == "image/jpeg"
    assert validate_content_type("application/pdf; charset=binary") == "application/pdf"
    with pytest.raises(DocValidationError) as exc:
        validate_content_type("text/html")
    assert exc.value.code == "ATTACHMENT_TYPE_NOT_ALLOWED"


def test_validate_intent_size_limits() -> None:
    digest = hashlib.sha256(PDF_DATA).hexdigest()
    result = validate_intent(
        file_name="a.pdf",
        content_type="application/pdf",
        size_bytes=len(PDF_DATA),
        sha256=digest,
        max_bytes=1024,
    )
    assert result.size_bytes == len(PDF_DATA)
    with pytest.raises(DocValidationError) as exc:
        validate_intent(
            file_name="a.pdf",
            content_type="application/pdf",
            size_bytes=2048,
            sha256=digest,
            max_bytes=1024,
        )
    assert exc.value.code == "ATTACHMENT_TOO_LARGE"
