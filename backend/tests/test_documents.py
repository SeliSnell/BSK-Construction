from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.documents.models import Document, DocumentCategory, DocumentVersion
from apps.organizations.models import Organization
from apps.projects.models import (
    Development,
    DevelopmentPhase,
    Project,
    ProjectCategory,
    Task,
    WorkPackage,
)
from apps.site_operations.models import SiteReportAttachment


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    },
)
class DocumentAPITests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.client = APIClient()
        self.manager = user_model.objects.create_user(
            username="documents-manager",
            password="Strong-Password-2026!",
        )
        self.viewer = user_model.objects.create_user(
            username="documents-viewer",
            password="Strong-Password-2026!",
        )
        self.outsider = user_model.objects.create_user(
            username="documents-outsider",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Documents Organization",
            code="documents-organization",
        )
        self.other_organization = Organization.objects.create(
            name="Other Documents Organization",
            code="other-documents-organization",
        )
        self.project = self.create_project(
            self.organization,
            "Documents Project",
            "documents-project",
        )
        self.other_project = self.create_project(
            self.organization,
            "Other Documents Project",
            "other-documents-project",
        )
        self.foreign_project = self.create_project(
            self.other_organization,
            "Foreign Documents Project",
            "foreign-documents-project",
        )
        self.category = DocumentCategory.objects.create(
            organization=self.organization,
            name="Drawings",
            code="drawings",
        )
        self.foreign_category = DocumentCategory.objects.create(
            organization=self.other_organization,
            name="Foreign Drawings",
            code="foreign-drawings",
        )
        self.assign(
            self.manager,
            self.organization,
            None,
            "documents-view",
            "documents-manage",
        )
        self.assign(
            self.viewer,
            self.organization,
            self.project,
            "documents-view",
        )
        self.assign(
            self.outsider,
            self.other_organization,
            self.foreign_project,
            "documents-view",
            "documents-manage",
        )

    def create_project(self, organization, name, code):
        development = Development.objects.create(
            organization=organization,
            name=f"{name} Development",
            code=f"{code}-development",
        )
        phase = DevelopmentPhase.objects.create(
            development=development,
            name=f"{name} Phase",
            code=f"{code}-phase",
            sequence=1,
        )
        category = ProjectCategory.objects.create(
            organization=organization,
            name=f"{name} Category",
            code=f"{code}-category",
        )
        return Project.objects.create(
            organization=organization,
            development_phase=phase,
            category=category,
            name=name,
            code=code,
        )

    def assign(self, user, organization, project, *permission_codes):
        role = Role.objects.create(
            code=f"{user.username}-documents-role",
            name=f"{user.username} Documents Role",
        )
        role.permissions.add(
            *AccessPermission.objects.filter(code__in=permission_codes)
        )
        RoleAssignment.objects.create(
            user=user,
            role=role,
            organization=organization,
            project_id=project.pk if project else None,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def upload_payload(
        self,
        project=None,
        category=None,
        file_name="drawing.pdf",
        file_content=b"%PDF-1.7\nsynthetic document",
        **overrides,
    ):
        payload = {
            "project": str((project or self.project).pk),
            "category": str((category or self.category).pk),
            "title": "Project drawing",
            "description": "Approved project drawing.",
            "file": SimpleUploadedFile(file_name, file_content),
        }
        payload.update(overrides)
        return payload

    def test_document_upload_versions_download_permissions_and_cleanup(self):
        self.authenticate(self.manager)
        response = self.client.post(
            "/api/documents/",
            self.upload_payload(change_notes="Initial drawing."),
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        document = Document.objects.get(pk=response.data["data"]["id"])
        version_one = DocumentVersion.objects.get(document=document)
        self.assertEqual(document.latest_version, 1)
        self.assertEqual(version_one.version_number, 1)
        self.assertEqual(version_one.file_name, "drawing.pdf")
        self.assertEqual(
            AuditLog.objects.filter(
                entity_id=str(document.pk),
                action=AuditAction.CREATE,
            ).count(),
            1,
        )

        second_version = self.client.post(
            f"/api/documents/{document.pk}/versions/",
            {
                "file": SimpleUploadedFile(
                    "drawing-revised.pdf",
                    b"%PDF-1.7\nrevised synthetic document",
                ),
                "change_notes": "Updated measurements.",
            },
            format="multipart",
        )
        self.assertEqual(
            second_version.status_code,
            status.HTTP_201_CREATED,
            second_version.data,
        )
        document.refresh_from_db()
        self.assertEqual(document.latest_version, 2)
        self.assertEqual(DocumentVersion.objects.filter(document=document).count(), 2)

        versions_response = self.client.get(
            f"/api/documents/{document.pk}/versions/"
        )
        self.assertEqual(versions_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [row["version_number"] for row in versions_response.data["data"]],
            [2, 1],
        )

        self.authenticate(self.viewer)
        download_response = self.client.get(
            f"/api/documents/{document.pk}/versions/{version_one.pk}/download/"
        )
        self.assertEqual(download_response.status_code, status.HTTP_200_OK)
        self.assertEqual(download_response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(download_response["Cache-Control"], "private, no-store")
        self.assertEqual(
            b"".join(download_response.streaming_content),
            b"%PDF-1.7\nsynthetic document",
        )
        self.assertEqual(
            self.client.post(
                f"/api/documents/{document.pk}/versions/",
                {
                    "file": SimpleUploadedFile(
                        "unauthorized.pdf",
                        b"%PDF-1.7\nnot allowed",
                    ),
                },
                format="multipart",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.outsider)
        self.assertEqual(
            self.client.get(f"/api/documents/{document.pk}/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate(self.manager)
        storage_names = list(
            document.versions.values_list("storage_name", flat=True)
        )
        with self.captureOnCommitCallbacks(execute=True):
            delete_response = self.client.delete(f"/api/documents/{document.pk}/")
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Document.objects.filter(pk=document.pk).exists())
        self.assertTrue(all(not default_storage.exists(name) for name in storage_names))

    def test_document_links_and_upload_file_type_are_validated(self):
        package = WorkPackage.objects.create(
            project=self.project,
            name="Main Package",
            code="documents-main-package",
            sequence=1,
        )
        second_package = WorkPackage.objects.create(
            project=self.project,
            name="Second Package",
            code="documents-second-package",
            sequence=2,
        )
        foreign_package = WorkPackage.objects.create(
            project=self.other_project,
            name="Other Project Package",
            code="documents-other-package",
            sequence=1,
        )
        task = Task.objects.create(
            project=self.project,
            work_package=package,
            name="Main Task",
            code="documents-main-task",
            sequence=1,
        )
        unrelated_task = Task.objects.create(
            project=self.project,
            work_package=second_package,
            name="Second Task",
            code="documents-second-task",
            sequence=1,
        )
        self.authenticate(self.manager)

        invalid_category = self.client.post(
            "/api/documents/",
            self.upload_payload(category=self.foreign_category),
            format="multipart",
        )
        self.assertEqual(invalid_category.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category", invalid_category.data["errors"])

        invalid_package = self.client.post(
            "/api/documents/",
            self.upload_payload(work_package=str(foreign_package.pk)),
            format="multipart",
        )
        self.assertEqual(invalid_package.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("work_package", invalid_package.data["errors"])

        mismatched_task = self.client.post(
            "/api/documents/",
            self.upload_payload(
                work_package=str(package.pk),
                task=str(unrelated_task.pk),
            ),
            format="multipart",
        )
        self.assertEqual(mismatched_task.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("task", mismatched_task.data["errors"])

        wrong_signature = self.client.post(
            "/api/documents/",
            self.upload_payload(file_content=b"not a PDF"),
            format="multipart",
        )
        self.assertEqual(wrong_signature.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", wrong_signature.data["errors"])

        valid = self.client.post(
            "/api/documents/",
            self.upload_payload(
                work_package=str(package.pk),
                task=str(task.pk),
            ),
            format="multipart",
        )
        self.assertEqual(valid.status_code, status.HTTP_201_CREATED, valid.data)

    @override_settings(MAX_UPLOAD_SIZE_BYTES=32)
    def test_document_and_version_uploads_enforce_size_limit_at_api_boundary(self):
        self.authenticate(self.manager)
        pdf_at_size = lambda size: b"%PDF-1.7\n" + b"x" * (size - 9)

        too_large = self.client.post(
            "/api/documents/",
            self.upload_payload(file_content=pdf_at_size(33)),
            format="multipart",
        )
        self.assertEqual(too_large.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", too_large.data["errors"])
        self.assertFalse(Document.objects.exists())

        exact_limit = self.client.post(
            "/api/documents/",
            self.upload_payload(file_content=pdf_at_size(32)),
            format="multipart",
        )
        self.assertEqual(exact_limit.status_code, status.HTTP_201_CREATED)
        document = Document.objects.get(pk=exact_limit.data["data"]["id"])
        version = document.versions.get(version_number=1)
        self.assertEqual(version.file_size, 32)
        self.assertTrue(default_storage.exists(version.storage_name))
        stored_names_before_rejected_version = {version.storage_name}

        rejected_version = self.client.post(
            f"/api/documents/{document.pk}/versions/",
            {"file": SimpleUploadedFile("oversized.pdf", pdf_at_size(33))},
            format="multipart",
        )
        self.assertEqual(rejected_version.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(document.versions.count(), 1)
        self.assertEqual(
            {item.storage_name for item in document.versions.all()},
            stored_names_before_rejected_version,
        )

    def test_document_categories_are_organization_scoped_and_manage_restricted(self):
        self.authenticate(self.manager)
        create_response = self.client.post(
            "/api/documents/categories/",
            {
                "organization": str(self.organization.pk),
                "name": "Site Photographs",
                "code": "site-photographs",
                "description": "Project site photographs.",
            },
            format="json",
        )
        self.assertEqual(
            create_response.status_code,
            status.HTTP_201_CREATED,
            create_response.data,
        )
        self.assertEqual(
            AuditLog.objects.filter(
                entity_type="documents.documentcategory",
                entity_id=create_response.data["data"]["id"],
                action=AuditAction.CREATE,
            ).count(),
            1,
        )

        category_move = self.client.patch(
            f"/api/documents/categories/{create_response.data['data']['id']}/",
            {"organization": str(self.other_organization.pk)},
            format="json",
        )
        self.assertEqual(category_move.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("organization", category_move.data["errors"])

        self.authenticate(self.viewer)
        list_response = self.client.get(
            "/api/documents/categories/?organization="
            f"{self.organization.pk}&page_size=100"
        )
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {
                row["id"]
                for row in list_response.data["data"]["results"]
            },
            {str(self.category.pk), create_response.data["data"]["id"]},
        )
        self.assertEqual(
            self.client.post(
                "/api/documents/categories/",
                {
                    "organization": str(self.organization.pk),
                    "name": "Unauthorized Category",
                    "code": "unauthorized-category",
                },
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_seed_demo_is_repeatable_and_creates_one_document_version(self):
        call_command("seed_demo", verbosity=0)
        call_command("seed_demo", verbosity=0)

        demo_document = Document.objects.get(
            project__code="RD-001",
            title="North Yard — Day 1 Site Progress Photograph",
        )
        self.assertEqual(demo_document.latest_version, 1)
        self.assertEqual(demo_document.versions.count(), 1)
        version = demo_document.versions.get()
        self.assertEqual(version.file_name, "north-yard-progress.png")
        self.assertTrue(default_storage.exists(version.storage_name))
        attachment = SiteReportAttachment.objects.get(
            report__project__code="RD-001",
            file_name="north-yard-day1-cleared.png",
        )
        self.assertEqual(
            SiteReportAttachment.objects.filter(
                report__project__code="RD-001",
                file_name="north-yard-day1-cleared.png",
            ).count(),
            1,
        )
        self.assertTrue(default_storage.exists(attachment.storage_name))
        self.assertEqual(attachment.file_extension, ".png")
        self.assertGreater(attachment.file_size, 0)
        default_storage.delete(attachment.storage_name)
        default_storage.delete(version.storage_name)
