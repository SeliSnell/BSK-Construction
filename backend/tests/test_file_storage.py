from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage, InMemoryStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings

from config.file_storage import store_uploaded_file, validate_uploaded_file


class UploadedFileValidationTests(SimpleTestCase):
    def test_accepts_allowed_signatures_and_restores_file_position(self):
        samples = (
            ("drawing.pdf", b"%PDF-1.7\nsample"),
            ("photo.jpg", b"\xff\xd8\xff\xe0sample"),
            ("photo.png", b"\x89PNG\r\n\x1a\nsample"),
            ("photo.webp", b"RIFFxxxxWEBPsample"),
        )

        for name, content in samples:
            with self.subTest(name=name):
                uploaded_file = SimpleUploadedFile(name, content)
                self.assertEqual(validate_uploaded_file(uploaded_file), "." + name.split(".")[-1])
                self.assertEqual(uploaded_file.tell(), 0)

    def test_rejects_mismatched_signature_and_extension(self):
        uploaded_file = SimpleUploadedFile(
            "drawing.pdf",
            b"\x89PNG\r\n\x1a\nsample",
            content_type="application/pdf",
        )

        with self.assertRaisesMessage(ValidationError, "contents do not match"):
            validate_uploaded_file(uploaded_file)

    def test_rejects_unsupported_and_empty_files(self):
        with self.assertRaisesMessage(ValidationError, "extension is not allowed"):
            validate_uploaded_file(SimpleUploadedFile("script.exe", b"MZ"))
        with self.assertRaisesMessage(ValidationError, "Empty files"):
            validate_uploaded_file(SimpleUploadedFile("empty.pdf", b""))

    @override_settings(MAX_UPLOAD_SIZE_BYTES=8)
    def test_rejects_files_over_configured_size_limit(self):
        uploaded_file = SimpleUploadedFile("drawing.pdf", b"%PDF-1.7\nsample")

        with self.assertRaisesMessage(ValidationError, "size limit"):
            validate_uploaded_file(uploaded_file)

    def test_storage_uses_opaque_name_and_preserves_contents(self):
        storage = InMemoryStorage()
        uploaded_file = SimpleUploadedFile(
            r"..\outside\drawing.pdf",
            b"%PDF-1.7\nsample",
        )
        uploaded_file.read(5)

        stored_name = store_uploaded_file(uploaded_file, storage=storage)

        self.assertTrue(stored_name.startswith("uploads/"))
        self.assertTrue(stored_name.endswith(".pdf"))
        self.assertNotIn("drawing", stored_name)
        self.assertEqual(uploaded_file.tell(), 5)
        with storage.open(stored_name) as stored_file:
            self.assertEqual(stored_file.read(), b"%PDF-1.7\nsample")

    def test_filesystem_storage_persists_and_deletes_upload_bytes(self):
        with TemporaryDirectory() as directory:
            storage = FileSystemStorage(location=directory)
            uploaded_file = SimpleUploadedFile(
                "site-plan.pdf",
                b"%PDF-1.7\nfilesystem sample",
            )

            stored_name = store_uploaded_file(uploaded_file, storage=storage)
            stored_path = Path(directory, stored_name)

            self.assertTrue(stored_path.is_file())
            self.assertEqual(stored_path.read_bytes(), b"%PDF-1.7\nfilesystem sample")
            storage.delete(stored_name)
            self.assertFalse(stored_path.exists())
