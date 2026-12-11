from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import PurePosixPath

from rest_framework import serializers

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.inventory.models import MaterialAllocation
from apps.projects.models import Project, ProjectContractor, Site, Task, WorkPackage
from apps.workforce.models import Worker
from config.file_storage import store_uploaded_file, validate_uploaded_file

from .models import (
    AttendanceRecord,
    EquipmentCustody,
    EquipmentUsage,
    MaterialConsumption,
    SiteReport,
    SiteReportAttachment,
    SiteReportActivity,
    SiteObservation,
    WorkforceDeployment,
)


class SiteReportSerializer(serializers.ModelSerializer):
    field_records = serializers.SerializerMethodField()
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    site = serializers.PrimaryKeyRelatedField(
        queryset=Site.objects.all(),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = SiteReport
        validators = []
        fields = (
            "id",
            "project",
            "site",
            "report_type",
            "report_date",
            "period_start",
            "period_end",
            "weather",
            "work_summary",
            "work_in_progress",
            "challenges",
            "delays",
            "safety_observations",
            "quality_observations",
            "supervisor_comment",
            "field_records",
            "status",
            "submitted_by",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "submitted_by",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        )

    def get_field_records(self, report):
        """Expose links to operational records already entered against this report."""
        sources = {
            "work_activities": ("activities", "activities"),
            "workforce_deployments": ("workforce_deployments", "workforce-deployments"),
            "attendance": ("attendance_records", "attendance"),
            "equipment_usage": ("equipment_usage_records", "equipment-usage"),
            "material_consumption": ("material_consumption_records", "material-consumption"),
            "observations": ("observations", "observations"),
        }
        result = {}
        for key, (relation, endpoint) in sources.items():
            records = getattr(report, relation).all()
            result[key] = {
                "count": records.count(),
                "records": [
                    {
                        "id": str(record.pk),
                        "url": f"/api/site/{endpoint}/{record.pk}/",
                    }
                    for record in records
                ],
            }
        return result

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        site = attrs.get("site", getattr(self.instance, "site", None))
        report_type = attrs.get(
            "report_type",
            getattr(self.instance, "report_type", None),
        )
        period_start = attrs.get(
            "period_start",
            getattr(self.instance, "period_start", None),
        )
        period_end = attrs.get(
            "period_end",
            getattr(self.instance, "period_end", None),
        )
        if report_type != SiteReport.ReportType.DAILY:
            if period_start is None or period_end is None:
                raise serializers.ValidationError(
                    {
                        "period_end":
                            "Periodic reports require both period start and period end."
                    }
                )
        if period_start and period_end and period_end < period_start:
            raise serializers.ValidationError(
                {"period_end": "Period end cannot be before period start."}
            )
        if site is not None and site.project_id != project.pk:
            raise serializers.ValidationError(
                {"site": "Site must belong to the selected project."}
            )
        site_is_new_or_changed = (
            self.instance is None
            or ("site" in attrs and site != self.instance.site)
        )
        if site is not None and site_is_new_or_changed and site.status != Site.Status.ACTIVE:
            raise serializers.ValidationError(
                {"site": "Inactive sites cannot be assigned to a new report."}
            )
        if self.instance is not None and self.instance.status not in {
            SiteReport.Status.DRAFT,
            SiteReport.Status.RETURNED,
        }:
            raise serializers.ValidationError(
                {"status": "Only draft or returned reports can be edited."}
            )
        report_date = attrs.get(
            "report_date",
            getattr(self.instance, "report_date", None),
        )
        if project is not None and report_type is not None and report_date is not None:
            conflicts = SiteReport.objects.filter(
                project=project,
                report_type=report_type,
                report_date=report_date,
                site=site,
            )
            if site is None:
                conflicts = conflicts.filter(site__isnull=True)
            if self.instance is not None:
                conflicts = conflicts.exclude(pk=self.instance.pk)
            if conflicts.exists():
                field = "site" if site is not None else "report_date"
                raise serializers.ValidationError(
                    {field: "A report of this type already exists for this project/site and date."}
                )
        return attrs


class SiteReportActivitySerializer(serializers.ModelSerializer):
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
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

    class Meta:
        model = SiteReportActivity
        fields = (
            "id",
            "report",
            "work_package",
            "task",
            "description",
            "work_completed",
            "work_in_progress",
            "quantity",
            "unit",
            "sequence",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        report = attrs.get("report", getattr(self.instance, "report", None))
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        task = attrs.get("task", getattr(self.instance, "task", None))
        if work_package is not None and work_package.project_id != report.project_id:
            raise serializers.ValidationError(
                {"work_package": "Work package must belong to the report project."}
            )
        if task is not None and task.project_id != report.project_id:
            raise serializers.ValidationError(
                {"task": "Task must belong to the report project."}
            )
        if report.status != SiteReport.Status.DRAFT:
            raise serializers.ValidationError(
                {"report": "Activities cannot be changed after submission."}
            )
        return attrs


class WorkforceDeploymentSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
        allow_null=True,
        required=False,
    )
    site = serializers.PrimaryKeyRelatedField(
        queryset=Site.objects.all(),
        allow_null=True,
        required=False,
    )
    user = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    worker = serializers.PrimaryKeyRelatedField(
        queryset=Worker.objects.filter(is_active=True),
        allow_null=True,
        required=False,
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
    contractor_assignment = serializers.PrimaryKeyRelatedField(
        queryset=ProjectContractor.objects.all(),
        allow_null=True,
        required=False,
    )
    assignee_display = serializers.ReadOnlyField()

    class Meta:
        model = WorkforceDeployment
        validators = []
        fields = (
            "id",
            "project",
            "site",
            "report",
            "user",
            "worker",
            "work_package",
            "task",
            "contractor_assignment",
            "assignee_display",
            "role_title",
            "shift",
            "deployment_date",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "assignee_display", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        report = attrs.get("report", getattr(self.instance, "report", None))
        site = attrs.get("site", getattr(self.instance, "site", None))
        user = attrs.get("user", getattr(self.instance, "user", None))
        worker = attrs.get("worker", getattr(self.instance, "worker", None))
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        task = attrs.get("task", getattr(self.instance, "task", None))
        contractor_assignment = attrs.get(
            "contractor_assignment",
            getattr(self.instance, "contractor_assignment", None),
        )
        deployment_date = attrs.get(
            "deployment_date",
            getattr(self.instance, "deployment_date", None),
        )

        if (
            self.instance is not None
            and self.instance.report is not None
            and self.instance.report.status != SiteReport.Status.DRAFT
        ):
            raise serializers.ValidationError(
                {"report": "Workforce deployments cannot be changed after report submission."}
            )
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError(
                {"project": "Workforce deployment project cannot be changed."}
            )
        if site is not None:
            if site.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"site": "Site must belong to the selected project."}
                )
            site_changed = self.instance is None or self.instance.site_id != site.pk
            if site_changed and site.status != Site.Status.ACTIVE:
                raise serializers.ValidationError(
                    {"site": "Only active Sites can be assigned to new deployments."}
                )
        if user is None and worker is None:
            raise serializers.ValidationError(
                {"user": "Specify either a user or a worker for the deployment."}
            )
        if user is not None and worker is not None:
            raise serializers.ValidationError(
                {"worker": "Specify either a user or a worker, not both."}
            )
        if worker is not None:
            if worker.organization_id != getattr(project, "organization_id", None):
                raise serializers.ValidationError(
                    {"worker": "Worker must belong to the project organization."}
                )
            worker_changed = (
                self.instance is None or self.instance.worker_id != worker.pk
            )
            if worker_changed and worker.status != Worker.Status.ACTIVE:
                raise serializers.ValidationError(
                    {"worker": "Only active workers can be deployed."}
                )
        if report is not None:
            if report.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"report": "Site report must belong to the selected project."}
                )
            if report.site_id != getattr(site, "pk", None):
                raise serializers.ValidationError(
                    {"report": "Report Site must match the deployment Site."}
                )
            if report.status != SiteReport.Status.DRAFT:
                raise serializers.ValidationError(
                    {"report": "Workforce deployments cannot be linked to submitted reports."}
                )
            if (
                report.report_type == SiteReport.ReportType.DAILY
                and deployment_date is not None
                and report.report_date != deployment_date
            ):
                raise serializers.ValidationError(
                    {"report": "Daily site report date must match deployment date."}
                )
            if (
                report.report_type != SiteReport.ReportType.DAILY
                and report.period_start is not None
                and report.period_end is not None
                and deployment_date is not None
                and not (report.period_start <= deployment_date <= report.period_end)
            ):
                raise serializers.ValidationError(
                    {"report": "Deployment date must fall within the report period."}
                )
        if (
            work_package is not None
            and work_package.project_id != getattr(project, "pk", None)
        ):
            raise serializers.ValidationError(
                {"work_package": "Work package must belong to the selected project."}
            )
        if task is not None:
            if task.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"task": "Task must belong to the selected project."}
                )
            if (
                work_package is not None
                and task.work_package_id != work_package.pk
            ):
                raise serializers.ValidationError(
                    {"task": "Task must belong to the selected work package."}
                )
        if (
            contractor_assignment is not None
            and contractor_assignment.project_id != getattr(project, "pk", None)
        ):
            raise serializers.ValidationError(
                {
                    "contractor_assignment": (
                        "Contractor assignment must belong to the selected project."
                    )
                }
            )
        if project is not None and deployment_date is not None:
            existing = WorkforceDeployment.objects.filter(
                project=project,
                site=site,
                deployment_date=deployment_date,
            )
            if self.instance is not None:
                existing = existing.exclude(pk=self.instance.pk)
            if user is not None and existing.filter(user=user).exists():
                raise serializers.ValidationError(
                    {
                        "user": (
                            "This user already has a deployment for this project and date."
                        )
                    }
                )
            if worker is not None and existing.filter(worker=worker).exists():
                raise serializers.ValidationError(
                    {
                        "worker": (
                            "This worker already has a deployment for this project and date."
                        )
                    }
                )
        return attrs


class AttendanceRecordSerializer(serializers.ModelSerializer):
    deployment = serializers.PrimaryKeyRelatedField(
        queryset=WorkforceDeployment.objects.select_related("project", "user", "worker"),
    )
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
        allow_null=True,
        required=False,
    )
    attendance_date = serializers.DateField(required=False)
    hours_worked = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        required=False,
    )
    assignee_display = serializers.ReadOnlyField(source="deployment.assignee_display")
    site = serializers.PrimaryKeyRelatedField(
        source="deployment.site",
        read_only=True,
    )

    class Meta:
        model = AttendanceRecord
        validators = []
        fields = (
            "id",
            "deployment",
            "report",
            "site",
            "assignee_display",
            "attendance_date",
            "status",
            "check_in",
            "check_out",
            "hours_worked",
            "notes",
            "recorded_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "assignee_display",
            "recorded_by",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        deployment = attrs.get(
            "deployment",
            getattr(self.instance, "deployment", None),
        )
        report = attrs.get("report", getattr(self.instance, "report", None))
        if (
            self.instance is not None
            and self.instance.report is not None
            and self.instance.report.status != SiteReport.Status.DRAFT
        ):
            raise serializers.ValidationError(
                {"report": "Attendance cannot be changed after report submission."}
            )
        if self.instance is not None and deployment != self.instance.deployment:
            raise serializers.ValidationError(
                {"deployment": "Attendance deployment cannot be changed."}
            )
        if deployment is not None and report is not None:
            if deployment.project_id != report.project_id:
                raise serializers.ValidationError(
                    {"report": "Attendance report must match the deployment project."}
                )
            if deployment.site_id != report.site_id:
                raise serializers.ValidationError(
                    {"report": "Attendance report Site must match the deployment Site."}
                )
            if report.report_date != deployment.deployment_date:
                raise serializers.ValidationError(
                    {"report": "Attendance report date must match deployment date."}
                )
            report_changed = self.instance is None or report != self.instance.report
            if report_changed and hasattr(report, "status") and report.status != SiteReport.Status.DRAFT:
                raise serializers.ValidationError(
                    {"report": "Attendance cannot be added after report submission."}
                )

        if "attendance_date" not in attrs and self.instance is None and deployment is not None:
            attrs["attendance_date"] = deployment.deployment_date

        attendance_date = attrs.get(
            "attendance_date",
            getattr(self.instance, "attendance_date", None),
        )
        check_in = attrs.get("check_in", getattr(self.instance, "check_in", None))
        check_out = attrs.get("check_out", getattr(self.instance, "check_out", None))
        if attendance_date and deployment is not None:
            if attendance_date != deployment.deployment_date:
                raise serializers.ValidationError(
                    {"attendance_date": "Attendance date must match deployment date."}
                )
        if check_in and check_out and check_out < check_in:
            raise serializers.ValidationError(
                {"check_out": "Check-out cannot be before check-in."}
            )
        if "hours_worked" in attrs:
            if attrs["hours_worked"] < 0:
                raise serializers.ValidationError(
                    {"hours_worked": "Hours worked cannot be negative."}
                )
        elif check_in is not None and check_out is not None and (
            self.instance is None or "check_in" in attrs or "check_out" in attrs
        ):
            duration_seconds = (
                datetime.combine(date.min, check_out)
                - datetime.combine(date.min, check_in)
            ).total_seconds()
            attrs["hours_worked"] = (
                Decimal(str(duration_seconds)) / Decimal("3600")
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        elif self.instance is None:
            attrs.setdefault("hours_worked", Decimal("0.00"))
        if deployment is not None and attendance_date is not None:
            existing = AttendanceRecord.objects.filter(
                deployment=deployment,
                attendance_date=attendance_date,
            )
            if self.instance is not None:
                existing = existing.exclude(pk=self.instance.pk)
            if report is not None:
                if existing.filter(report=report).exists():
                    raise serializers.ValidationError(
                        {
                            "report": (
                                "Attendance for this deployment, report, and date already exists."
                            )
                        }
                    )
            elif existing.filter(report__isnull=True).exists():
                raise serializers.ValidationError(
                    {
                        "attendance_date": (
                            "Standalone attendance for this deployment and date already exists."
                        )
                    }
                )
        return attrs


class EquipmentUsageSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
        allow_null=True,
        required=False,
    )
    operator = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = EquipmentUsage
        fields = (
            "id",
            "project",
            "report",
            "equipment_name",
            "equipment_identifier",
            "usage_date",
            "hours_used",
            "operator",
            "notes",
            "recorded_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "recorded_by", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        report = attrs.get("report", getattr(self.instance, "report", None))
        usage_date = attrs.get(
            "usage_date",
            getattr(self.instance, "usage_date", None),
        )
        hours_used = attrs.get(
            "hours_used",
            getattr(self.instance, "hours_used", None),
        )
        if (
            self.instance is not None
            and self.instance.report is not None
            and self.instance.report.status != SiteReport.Status.DRAFT
        ):
            raise serializers.ValidationError(
                {"report": "Equipment usage cannot be changed after report submission."}
            )
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError(
                {"project": "Equipment usage project cannot be changed."}
            )
        if report is not None:
            if report.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"report": "Site report must belong to the selected project."}
                )
            if report.report_date != usage_date:
                raise serializers.ValidationError(
                    {"report": "Site report date must match equipment usage date."}
                )
            if report.status != SiteReport.Status.DRAFT:
                raise serializers.ValidationError(
                    {"report": "Equipment usage cannot be changed after report submission."}
                )
        if hours_used is not None and hours_used < 0:
            raise serializers.ValidationError(
                {"hours_used": "Hours used cannot be negative."}
            )
        return attrs


class EquipmentCustodySerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    site = serializers.PrimaryKeyRelatedField(
        queryset=Site.objects.all(), allow_null=True, required=False
    )
    issued_to_user = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    issued_to_worker = serializers.PrimaryKeyRelatedField(
        queryset=Worker.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    issued_by = serializers.PrimaryKeyRelatedField(read_only=True)
    issued_at = serializers.DateTimeField(read_only=True)
    returned_by = serializers.PrimaryKeyRelatedField(read_only=True)
    returned_at = serializers.DateTimeField(read_only=True)
    custodian_display = serializers.ReadOnlyField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = EquipmentCustody
        fields = (
            "id",
            "project",
            "site",
            "equipment_name",
            "equipment_identifier",
            "issued_to_user",
            "issued_to_worker",
            "custodian_display",
            "issued_by",
            "issued_at",
            "condition_out",
            "issue_notes",
            "returned_by",
            "returned_at",
            "condition_in",
            "return_notes",
            "status",
        )
        read_only_fields = (
            "id",
            "custodian_display",
            "issued_by",
            "issued_at",
            "returned_by",
            "returned_at",
            "condition_in",
            "return_notes",
            "status",
        )

    def get_status(self, custody):
        return "returned" if custody.is_returned else "issued"

    def validate(self, attrs):
        project = attrs.get("project")
        site = attrs.get("site")
        user = attrs.get("issued_to_user")
        worker = attrs.get("issued_to_worker")
        identifier = attrs.get("equipment_identifier", "").strip()

        if (user is None) == (worker is None):
            raise serializers.ValidationError(
                {"issued_to_user": "Specify exactly one user account or Worker."}
            )
        if site is not None:
            if site.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"site": "Site must belong to the equipment custody project."}
                )
            if site.status != Site.Status.ACTIVE:
                raise serializers.ValidationError(
                    {"site": "Equipment can only be issued to an active Site."}
                )
        if worker is not None:
            if worker.organization_id != getattr(project, "organization_id", None):
                raise serializers.ValidationError(
                    {"issued_to_worker": "Worker must belong to the project organization."}
                )
            if worker.status != Worker.Status.ACTIVE:
                raise serializers.ValidationError(
                    {"issued_to_worker": "Equipment can only be issued to an active Worker."}
                )
        if identifier and project is not None and EquipmentCustody.objects.filter(
            project=project,
            equipment_identifier=identifier,
            returned_at__isnull=True,
        ).exists():
            raise serializers.ValidationError(
                {"equipment_identifier": "This equipment is already issued and has not been returned."}
            )
        attrs["equipment_identifier"] = identifier
        return attrs


class EquipmentCustodyReturnSerializer(serializers.Serializer):
    condition_in = serializers.CharField(required=False, allow_blank=True)
    return_notes = serializers.CharField(required=False, allow_blank=True)


class MaterialConsumptionSerializer(serializers.ModelSerializer):
    material_name = serializers.CharField(required=False)
    unit = serializers.CharField(required=False)
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    site = serializers.PrimaryKeyRelatedField(
        queryset=Site.objects.all(), allow_null=True, required=False
    )
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
        allow_null=True,
        required=False,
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
    allocation = serializers.PrimaryKeyRelatedField(
        queryset=MaterialAllocation.objects.filter(remaining_quantity__gt=0).select_related("material", "project"),
        allow_null=False,
        required=False,
    )
    stock_movement = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = MaterialConsumption
        fields = (
            "id",
            "project",
            "site",
            "report",
            "work_package",
            "task",
            "allocation",
            "stock_movement",
            "material_name",
            "material_identifier",
            "consumption_date",
            "quantity",
            "unit",
            "notes",
            "recorded_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "recorded_by", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        report = attrs.get("report", getattr(self.instance, "report", None))
        site = attrs.get("site", getattr(self.instance, "site", None))
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        task = attrs.get("task", getattr(self.instance, "task", None))
        consumption_date = attrs.get(
            "consumption_date",
            getattr(self.instance, "consumption_date", None),
        )
        quantity = attrs.get(
            "quantity",
            getattr(self.instance, "quantity", None),
        )

        if (
            self.instance is not None
            and self.instance.allocation_id is not None
        ):
            raise serializers.ValidationError(
                {"allocation": "Stock-linked consumption records are immutable."}
            )
        if (
            self.instance is not None
            and self.instance.report is not None
            and self.instance.report.status != SiteReport.Status.DRAFT
        ):
            raise serializers.ValidationError(
                {"report": "Material consumption cannot be changed after report submission."}
            )
        if self.instance is not None and project != self.instance.project:
            raise serializers.ValidationError(
                {"project": "Material consumption project cannot be changed."}
            )
        if report is not None:
            if report.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"report": "Site report must belong to the selected project."}
                )
            if report.report_date != consumption_date:
                raise serializers.ValidationError(
                    {"report": "Site report date must match material consumption date."}
                )
            if report.status != SiteReport.Status.DRAFT:
                raise serializers.ValidationError(
                    {"report": "Material consumption cannot be added after report submission."}
                )
        if work_package is not None and work_package.project_id != getattr(
            project,
            "pk",
            None,
        ):
            raise serializers.ValidationError(
                {"work_package": "Work package must belong to the selected project."}
            )
        if task is not None:
            if task.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"task": "Task must belong to the selected project."}
                )
            if (
                work_package is not None
                and task.work_package_id != work_package.pk
            ):
                raise serializers.ValidationError(
                    {"task": "Task must belong to the selected work package."}
                )
        if quantity is not None and quantity <= 0:
            raise serializers.ValidationError(
                {"quantity": "Quantity must be greater than zero."}
            )
        allocation = attrs.get("allocation")
        if self.instance is None and allocation is None:
            raise serializers.ValidationError(
                {"allocation": "Choose an available project material allocation."}
            )
        if allocation is not None:
            if allocation.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"allocation": "Allocation must belong to the selected project."}
                )
            if quantity is not None and quantity > allocation.remaining_quantity:
                raise serializers.ValidationError(
                    {"quantity": "Consumption exceeds the allocation quantity remaining."}
                )
            if site is None:
                site = allocation.site
        if site is None and report is not None:
            site = report.site
        if site is not None:
            if site.project_id != getattr(project, "pk", None):
                raise serializers.ValidationError(
                    {"site": "Site must belong to the consumption project."}
                )
            if allocation is not None and allocation.site_id not in {None, site.pk}:
                raise serializers.ValidationError(
                    {"site": "Consumption Site must match the material allocation Site."}
                )
        if report is not None and report.site_id != getattr(site, "pk", None):
            raise serializers.ValidationError(
                {"report": "Site report Site must match the material consumption Site."}
            )
        if site is not None:
            attrs["site"] = site
        if allocation is not None:
            attrs["material_name"] = allocation.material.name
            attrs["material_identifier"] = allocation.material.code
            attrs["unit"] = allocation.material.unit_of_measure
        return attrs


class SiteReportAttachmentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True)
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
    )

    class Meta:
        model = SiteReportAttachment
        fields = (
            "id",
            "report",
            "kind",
            "file",
            "file_name",
            "file_extension",
            "file_size",
            "description",
            "uploaded_by",
            "created_at",
        )
        read_only_fields = (
            "id",
            "file_name",
            "file_extension",
            "file_size",
            "uploaded_by",
            "created_at",
        )

    def validate_file(self, uploaded_file):
        try:
            validate_uploaded_file(uploaded_file)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return uploaded_file

    def validate(self, attrs):
        report = attrs["report"]
        if report.status != SiteReport.Status.DRAFT:
            raise serializers.ValidationError(
                {"report": "Attachments can only be added to draft reports."}
            )
        extension = validate_uploaded_file(attrs["file"])
        if (
            attrs["kind"] == SiteReportAttachment.Kind.PHOTO
            and extension not in {".jpg", ".jpeg", ".png", ".webp"}
        ):
            raise serializers.ValidationError(
                {"file": "Photographs must be JPEG, PNG, or WebP images."}
            )
        return attrs

    def create(self, validated_data):
        uploaded_file = validated_data.pop("file")
        extension = validate_uploaded_file(uploaded_file)
        original_name = PurePosixPath(
            str(uploaded_file.name).replace("\\", "/")
        ).name
        if not original_name:
            original_name = f"upload{extension}"
        stem = PurePosixPath(original_name).stem
        file_name = f"{stem[:255 - len(extension)]}{extension}"
        storage_name = store_uploaded_file(uploaded_file)
        validated_data.update(
            {
                "file_name": file_name,
                "file_extension": extension,
                "file_size": uploaded_file.size,
                "storage_name": storage_name,
            }
        )
        try:
            return super().create(validated_data)
        except Exception:
            default_storage.delete(storage_name)
            raise


class SiteObservationSerializer(serializers.ModelSerializer):
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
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
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = SiteObservation
        fields = (
            "id",
            "report",
            "work_package",
            "task",
            "category",
            "severity",
            "status",
            "title",
            "description",
            "location",
            "assigned_to",
            "due_date",
            "resolution",
            "resolved_at",
            "reported_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "resolved_at",
            "reported_by",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        report = attrs.get("report", getattr(self.instance, "report", None))
        category = attrs.get(
            "category",
            getattr(self.instance, "category", None),
        )
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        task = attrs.get("task", getattr(self.instance, "task", None))

        if self.instance is None:
            if report.status != SiteReport.Status.DRAFT:
                raise serializers.ValidationError(
                    {"report": "Observations can only be added to draft reports."}
                )
            if attrs.get("status", SiteObservation.Status.OPEN) != SiteObservation.Status.OPEN:
                raise serializers.ValidationError(
                    {"status": "New observations must start open."}
                )
        else:
            if report != self.instance.report:
                raise serializers.ValidationError(
                    {"report": "An observation cannot be moved to another report."}
                )
            if category != self.instance.category:
                raise serializers.ValidationError(
                    {"category": "An observation category cannot be changed."}
                )
            if report.status != SiteReport.Status.DRAFT:
                allowed_follow_up_fields = {
                    "assigned_to",
                    "due_date",
                    "resolution",
                    "status",
                }
                changed_fields = set(attrs)
                if not changed_fields.issubset(allowed_follow_up_fields):
                    raise serializers.ValidationError(
                        {
                            "report":
                                "Submitted report observations only allow follow-up updates."
                        }
                    )

        project_id = report.project_id if report is not None else None
        if (
            work_package is not None
            and work_package.project_id != project_id
        ):
            raise serializers.ValidationError(
                {"work_package": "Work package must belong to the report project."}
            )
        if task is not None:
            if task.project_id != project_id:
                raise serializers.ValidationError(
                    {"task": "Task must belong to the report project."}
                )
            if (
                work_package is not None
                and task.work_package_id != work_package.pk
            ):
                raise serializers.ValidationError(
                    {"task": "Task must belong to the selected work package."}
                )

        if self.instance is not None and "status" in attrs:
            current_status = self.instance.status
            new_status = attrs["status"]
            allowed_transitions = {
                SiteObservation.Status.OPEN: {
                    SiteObservation.Status.IN_PROGRESS,
                    SiteObservation.Status.RESOLVED,
                },
                SiteObservation.Status.IN_PROGRESS: {
                    SiteObservation.Status.OPEN,
                    SiteObservation.Status.RESOLVED,
                },
                SiteObservation.Status.RESOLVED: {
                    SiteObservation.Status.IN_PROGRESS,
                },
            }
            if new_status != current_status and new_status not in (
                allowed_transitions.get(current_status, set())
            ):
                raise serializers.ValidationError(
                    {"status": "This observation status transition is not allowed."}
                )
        if self.instance is not None:
            effective_status = attrs.get("status", self.instance.status)
            resolution = attrs.get("resolution", self.instance.resolution)
            if (
                effective_status == SiteObservation.Status.RESOLVED
                and not resolution.strip()
            ):
                raise serializers.ValidationError(
                    {"resolution": "A resolution is required to resolve an observation."}
                )
        return attrs

    def update(self, instance, validated_data):
        new_status = validated_data.get("status", instance.status)
        if new_status != instance.status:
            validated_data["resolved_at"] = (
                timezone.now()
                if new_status == SiteObservation.Status.RESOLVED
                else None
            )
        return super().update(instance, validated_data)
