from pathlib import PurePosixPath

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.storage import default_storage
from django.db import DatabaseError, transaction
from rest_framework import serializers

from config.file_storage import store_uploaded_file, validate_uploaded_file

from .models import Document, DocumentVersion


CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def document_file_name(uploaded_file, extension):
    original_name = PurePosixPath(
        str(uploaded_file.name).replace("\\", "/")
    ).name
    if not original_name:
        original_name = f"upload{extension}"
    stem = PurePosixPath(original_name).stem
    return f"{stem[:255 - len(extension)]}{extension}"


def validate_document_file(uploaded_file):
    try:
        return validate_uploaded_file(uploaded_file)
    except DjangoValidationError as error:
        raise serializers.ValidationError(error.messages) from error


def create_document_version(document, uploaded_file, uploader, change_notes=""):
    extension = validate_document_file(uploaded_file)
    file_name = document_file_name(uploaded_file, extension)
    storage_name = store_uploaded_file(uploaded_file)
    try:
        with transaction.atomic():
            locked_document = Document.objects.select_for_update().get(
                pk=document.pk
            )
            version = DocumentVersion.objects.create(
                document=locked_document,
                version_number=locked_document.latest_version + 1,
                file_name=file_name,
                file_extension=extension,
                file_size=uploaded_file.size,
                storage_name=storage_name,
                change_notes=change_notes,
                uploaded_by=uploader,
            )
            locked_document.latest_version = version.version_number
            locked_document.save(update_fields=("latest_version", "updated_at"))
            document.latest_version = locked_document.latest_version
            document.updated_at = locked_document.updated_at
    except (DatabaseError, Document.DoesNotExist):
        default_storage.delete(storage_name)
        raise
    return version
