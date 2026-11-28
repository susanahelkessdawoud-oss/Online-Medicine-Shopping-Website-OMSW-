"""File storage adapters.

ProductImageStore: public product pictures, type checked by content (not by file name).
PrescriptionStore: private prescription files, encrypted at rest with Fernet (FR-050, NFR-016).
"""
import base64
import hashlib
import os
import secrets

from cryptography.fernet import Fernet, InvalidToken

from ..filetypes import StorageError, sniff_document, sniff_image  # noqa: F401 (re-exported)

class ProductImageStore:
    MAX_BYTES = 2 * 1024 * 1024

    def __init__(self, folder):
        self.folder = folder

    def save(self, data: bytes) -> str:
        if len(data) > self.MAX_BYTES:
            raise StorageError("The image is larger than 2 MB.")
        ext = sniff_image(data)
        if ext is None:
            raise StorageError("The image must be a JPG, PNG or WebP file.")
        os.makedirs(self.folder, exist_ok=True)
        name = secrets.token_hex(16) + ext
        with open(os.path.join(self.folder, name), "wb") as fh:
            fh.write(data)
        return name


def _fernet(key_material: str) -> Fernet:
    try:
        return Fernet(key_material.encode())
    except (ValueError, TypeError):
        # Derive a valid 32-byte urlsafe key from an arbitrary secret.
        return Fernet(base64.urlsafe_b64encode(hashlib.sha256(key_material.encode()).digest()))


class PrescriptionStore:
    def __init__(self, folder, key_material):
        self.folder = folder
        self.fernet = _fernet(key_material)

    def save(self, data: bytes) -> str:
        os.makedirs(self.folder, exist_ok=True)
        name = secrets.token_hex(20) + ".bin"
        with open(os.path.join(self.folder, name), "wb") as fh:
            fh.write(self.fernet.encrypt(data))
        return name

    def load(self, name: str) -> bytes:
        if not name or "/" in name or "\\" in name or name.startswith("."):
            raise StorageError("Invalid file reference.")
        try:
            with open(os.path.join(self.folder, name), "rb") as fh:
                return self.fernet.decrypt(fh.read())
        except (OSError, InvalidToken) as exc:
            raise StorageError("The prescription file could not be read.") from exc
