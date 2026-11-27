"""File storage adapters.

ProductImageStore: public product pictures, type checked by content (not by file name).
PrescriptionStore: private prescription files, encrypted at rest with Fernet (FR-050, NFR-016).
"""
import base64
import hashlib
import os
import secrets

from cryptography.fernet import Fernet, InvalidToken

IMAGE_SIGNATURES = {
    b"\xff\xd8\xff": ".jpg",
    b"\x89PNG\r\n\x1a\n": ".png",
}


class StorageError(Exception):
    pass


def sniff_image(data: bytes):
    for sig, ext in IMAGE_SIGNATURES.items():
        if data.startswith(sig):
            return ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def sniff_document(data: bytes):
    """Prescription types (TBD-03): JPG, PNG, PDF."""
    if data.startswith(b"%PDF-"):
        return ".pdf", "application/pdf"
    ext = sniff_image(data)
    if ext == ".jpg":
        return ext, "image/jpeg"
    if ext == ".png":
        return ext, "image/png"
    return None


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
