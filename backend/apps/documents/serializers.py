from django.db import transaction
from rest_framework import serializers

from apps.documents.services import create_document_version, validate_document_file
from apps.organizations.models import Organization
from apps.projects.models import Project, Task, WorkPackage

from .models import Document, DocumentCategory, DocumentVersion


def validate_document_links(project, category, work_package, task, instance=None):
    if instance is not None and project != instance.project:
        raise serializers.ValidationError(
            {"project": "A document cannot be moved to another project."}
        )
    if category.organization_id != project.organization_id:
        raise serializers.ValidationError(
            {"category": "Category must belong to the project organization."}
        )
    if work_package is not None and work_package.project_id != project.pk:
        raise serializers.ValidationError(
            {"work_package": "Work package must belong to the document project."}
        )
    if task is not None:
        if task.project_id != project.pk:
            raise serializers.ValidationError(
                {"task": "Task must belong to the document project."}
            )
        if (
            work_package is not None
            and task.work_package_id != work_package.pk
        ):
            raise serializers.ValidationError(
                {"task": "Task must belong to the selected work package."}
            )


class DocumentCategorySerializer(serializers.ModelSerializer):
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(is_active=True),
    )

    class Meta:
        model = DocumentCategory
        fields = (
            "id",
            "organization",
            "name",
            "code",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_organization(self, organization):
        if (
            self.instance is not None
            and organization.pk != self.instance.organization_id
        ):
            raise serializers.ValidationError(
                "Document categories cannot be moved between organizations."
            )
        return organization


class DocumentSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    category = serializers.PrimaryKeyRelatedField(
        queryset=DocumentCategory.objects.all(),
    )
    category_name = serializers.CharField(source="category.name", read_only=True)
    project_development_id = serializers.UUIDField(
        source="project.development_phase.development_id",
        read_only=True,
    )
    work_package = serializers.PrimaryKeyRelatedField(
        queryset=WorkPackage.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    task = serializers.PrimaryKeyRelatedField(
        queryset=Task.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Document
        fields = (
            "id",
            "project",
            "project_development_id",
            "category",
            "category_name",
            "work_package",
            "task",
            "title",
            "description",
            "latest_version",
            "created_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "latest_version",
            "created_by",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        category = attrs.get("category", getattr(self.instance, "category", None))
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        task = attrs.get("task", getattr(self.instance, "task", None))
        validate_document_links(project, category, work_package, task, self.instance)
        return attrs

    def validate_category(self, category):
        if not category.is_active and (
            self.instance is None or category != self.instance.category
        ):
            raise serializers.ValidationError("Choose an active document category.")
        return category


class DocumentUploadSerializer(DocumentSerializer):
    file = serializers.FileField(write_only=True)
    change_notes = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
    )

    class Meta(DocumentSerializer.Meta):
        fields = DocumentSerializer.Meta.fields + ("file", "change_notes")

    def validate_file(self, uploaded_file):
        validate_document_file(uploaded_file)
        return uploaded_file

    def create(self, validated_data):
        uploaded_file = validated_data.pop("file")
        change_notes = validated_data.pop("change_notes", "")
        created_by = validated_data.pop("created_by")
        with transaction.atomic():
            document = Document.objects.create(
                latest_version=0,
                created_by=created_by,
                **validated_data,
            )
            create_document_version(
                document,
                uploaded_file,
                created_by,
                change_notes,
            )
        return document


class DocumentVersionUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    change_notes = serializers.CharField(required=False, allow_blank=True)

    def validate_file(self, uploaded_file):
        validate_document_file(uploaded_file)
        return uploaded_file


class DocumentVersionSerializer(serializers.ModelSerializer):
    uploaded_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = DocumentVersion
        fields = (
            "id",
            "version_number",
            "file_name",
            "file_extension",
            "file_size",
            "change_notes",
            "uploaded_by",
            "created_at",
        )
        read_only_fields = fields
