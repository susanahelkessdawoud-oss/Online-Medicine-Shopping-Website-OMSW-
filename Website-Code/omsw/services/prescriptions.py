"""Prescription upload (FR-048..FR-050) — validation and encrypted storage. Review is added in Task 8."""
from dataclasses import dataclass

from flask import current_app

from ..filetypes import sniff_document
from .validation import ValidationError


@dataclass
class PrescriptionUpload:
    data: bytes
    original_name: str
    content_type: str


def store():
    """The prescription store adapter configured in the app factory (encrypted at rest)."""
    return current_app.extensions["prescription_store"]


def read_upload(file_storage, field="prescription") -> PrescriptionUpload:
    """TBD-03: JPG, PNG or PDF, at most 5 MB. The type is decided by the file content, not its name."""
    if file_storage is None or not file_storage.filename:
        raise ValidationError({field: "Upload the prescription (JPG, PNG or PDF, at most 5 MB) to continue."})
    limit = current_app.config["PRESCRIPTION_MAX_BYTES"]
    data = file_storage.read(limit + 1)
    if len(data) > limit:
        raise ValidationError({field: "The prescription file is larger than 5 MB. Upload a smaller scan or photo."})
    if not data:
        raise ValidationError({field: "The prescription file is empty."})
    kind = sniff_document(data)
    if kind is None:
        raise ValidationError({field: "The prescription must be a JPG, PNG or PDF file."})
    name = (file_storage.filename or "prescription").replace("\\", "/").rsplit("/", 1)[-1][:200]
    return PrescriptionUpload(data, name, kind[1])
