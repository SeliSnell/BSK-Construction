import os
import uuid
from pathlib import PurePosixPath
from typing import Callable

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import Storage, default_storage
from django.core.files.uploadedfile import UploadedFile


_SIGNATURES: dict[str, Callable[[bytes], bool]] = {
    ".pdf": lambda header: header.startswith(b"%PDF-"),
    ".jpg": lambda header: header.startswith(b"\xff\xd8\xff"),
    ".jpeg": lambda header: header.startswith(b"\xff\xd8\xff"),
    ".png": lambda header: header.startswith(b"\x89PNG\r\n\x1a\n"),
    ".webp": lambda header: header[:4] == b"RIFF" and header[8:12] == b"WEBP",
}


def validate_uploaded_file(uploaded_file: UploadedFile) -> str:
    if uploaded_file.size < 1:
        raise ValidationError("Empty files are not allowed.")
    if uploaded_file.size > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(
            f"File exceeds the {settings.MAX_UPLOAD_SIZE_BYTES}-byte size limit."
        )

    filename = str(uploaded_file.name).replace("\\", "/")
    extension = PurePosixPath(filename).suffix.lower()
    signature_check = _SIGNATURES.get(extension)
    if signature_check is None:
        raise ValidationError("This file extension is not allowed.")

    position = uploaded_file.tell()
    uploaded_file.seek(0)
    try:
        header = uploaded_file.read(12)
    finally:
        uploaded_file.seek(position)

    if not signature_check(header):
        raise ValidationError("File contents do not match the allowed file type.")

    return extension


def store_uploaded_file(
    uploaded_file: UploadedFile,
    storage: Storage | None = None,
) -> str:
    extension = validate_uploaded_file(uploaded_file)
    storage_backend = storage or default_storage
    target_name = f"uploads/{uuid.uuid4().hex}{extension}"
    position = uploaded_file.tell()
    uploaded_file.seek(0)
    try:
        return storage_backend.save(target_name, uploaded_file)
    finally:
        uploaded_file.seek(position)
