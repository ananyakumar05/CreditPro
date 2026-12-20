"""Upload validation: real file signatures, allowed types and safe display names."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True)
class FileType:
    content_type: str
    extensions: frozenset[str]
    signature: bytes


ALLOWED_TYPES: tuple[FileType, ...] = (
    FileType("application/pdf", frozenset({".pdf"}), b"%PDF-"),
    FileType("image/png", frozenset({".png"}), b"\x89PNG\r\n\x1a\n"),
    FileType("image/jpeg", frozenset({".jpg", ".jpeg"}), b"\xff\xd8\xff"),
)
ALLOWED_EXTENSIONS = sorted(ext for t in ALLOWED_TYPES for ext in t.extensions)


class UploadRejected(ValueError):
    pass


def detect_type(content: bytes) -> FileType | None:
    for file_type in ALLOWED_TYPES:
        if content.startswith(file_type.signature):
            return file_type
    return None


def sanitize_filename(raw_name: str | None) -> str:
    """A display-only name: no paths, no control characters, bounded length."""
    name = PurePosixPath((raw_name or "").replace("\\", "/")).name
    name = unicodedata.normalize("NFKC", name)
    name = re.sub(r"[^\w.\- ()]+", "_", name).strip(" ._")
    if not name:
        name = "document"
    stem, dot, ext = name.rpartition(".")
    if dot and len(name) > 120:
        name = f"{stem[: 120 - len(ext) - 1]}.{ext}"
    return name[:120]


def validate_upload(raw_name: str | None, content: bytes, *, max_bytes: int) -> tuple[FileType, str]:
    """Check size, real signature and extension; return the detected type and safe name."""
    if not content:
        raise UploadRejected("The file is empty.")
    if len(content) > max_bytes:
        raise UploadRejected(f"The file is larger than {max_bytes // (1024 * 1024)} MB.")
    safe_name = sanitize_filename(raw_name)
    extension = PurePosixPath(safe_name.lower()).suffix
    if extension not in ALLOWED_EXTENSIONS:
        raise UploadRejected("Only PDF, PNG and JPG files are accepted.")
    detected = detect_type(content)
    if detected is None:
        raise UploadRejected(
            "The file content is not a valid PDF, PNG or JPG (its contents do not match)."
        )
    if extension not in detected.extensions:
        raise UploadRejected("The file extension does not match the file's actual type.")
    return detected, safe_name
