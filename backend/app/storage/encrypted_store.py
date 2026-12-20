"""Private, encrypted-at-rest storage for evidence documents.

Files are encrypted with Fernet (AES-128-CBC + HMAC-SHA256) using keys from
``DOCUMENT_ENCRYPTION_KEYS`` and written under ``PRIVATE_UPLOAD_DIR`` with random
names (``<storage_key>.enc``). Nothing here is ever served directly by a web
server; files are only returned through authenticated, authorised API routes.

Known limitations (documented): keys live in the local ``.env`` (no KMS/HSM);
rotating keys does not re-encrypt existing files; losing a key makes the files
encrypted with it unreadable.
"""

from __future__ import annotations

import logging
import os
import re
import tempfile
import uuid
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import settings

logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
ENCRYPTION_SCHEME = "FERNET_V1"
_STORAGE_KEY_PATTERN = re.compile(r"^[0-9a-f]{32}$")


class StorageNotConfiguredError(RuntimeError):
    """No usable encryption key is configured."""


class StorageReadError(RuntimeError):
    """A stored file is missing or cannot be decrypted."""


def _upload_dir() -> Path:
    configured = Path(settings.PRIVATE_UPLOAD_DIR)
    directory = configured if configured.is_absolute() else BACKEND_ROOT / configured
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _cipher() -> MultiFernet:
    raw_keys = [k.strip() for k in settings.DOCUMENT_ENCRYPTION_KEYS.split(",") if k.strip()]
    if not raw_keys:
        raise StorageNotConfiguredError("DOCUMENT_ENCRYPTION_KEYS is not set.")
    try:
        return MultiFernet([Fernet(key.encode()) for key in raw_keys])
    except (ValueError, TypeError) as exc:
        raise StorageNotConfiguredError(
            "DOCUMENT_ENCRYPTION_KEYS contains an invalid Fernet key."
        ) from exc


def ensure_configured() -> None:
    """Raise StorageNotConfiguredError early, before any file is accepted."""
    _cipher()


def _path_for(storage_key: str) -> Path:
    if not _STORAGE_KEY_PATTERN.fullmatch(storage_key):
        raise StorageReadError("Invalid storage key.")
    return _upload_dir() / f"{storage_key}.enc"


def save_encrypted(content: bytes) -> str:
    """Encrypt and atomically write content; return the new random storage key."""
    token = _cipher().encrypt(content)
    storage_key = uuid.uuid4().hex
    target = _path_for(storage_key)
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".upload-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(token)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, target)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise
    return storage_key


def read_decrypted(storage_key: str) -> bytes:
    path = _path_for(storage_key)
    cipher = _cipher()
    try:
        token = path.read_bytes()
    except FileNotFoundError as exc:
        logger.error("Encrypted document file is missing: %s", storage_key)
        raise StorageReadError("Stored file is missing.") from exc
    try:
        return cipher.decrypt(token)
    except InvalidToken as exc:
        logger.error("Encrypted document could not be decrypted (wrong key?): %s", storage_key)
        raise StorageReadError("Stored file could not be decrypted.") from exc


def delete_file(storage_key: str) -> None:
    """Remove a stored file; a missing file is logged, not raised."""
    try:
        _path_for(storage_key).unlink()
    except FileNotFoundError:
        logger.warning("Tried to delete a missing document file: %s", storage_key)


def stored_path(storage_key: str) -> Path:
    """Path of the encrypted file (used by tests to confirm it is not plaintext)."""
    return _path_for(storage_key)
