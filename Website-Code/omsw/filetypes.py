"""File-type checks shared by services and storage adapters (pure functions, no I/O)."""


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
